"""Authentication, HS256 JWT in HttpOnly cookie, CSRF verification, RBAC, and staff helpers."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime, timezone
from typing import Any

import bcrypt
from fastapi import Depends, HTTPException, Request, Response, status

from .db import get_connection

SESSION_COOKIE_NAME = "session_token"
CSRF_COOKIE_NAME = "csrf_token"
TOKEN_TTL_SECONDS = 2 * 60 * 60  # 2 hours

_EPHEMERAL_DEV_SECRET = secrets.token_urlsafe(32)
_LOGIN_ATTEMPTS: dict[str, deque[float]] = defaultdict(deque)
RATE_LIMIT_MAX = 5
RATE_LIMIT_WINDOW_SEC = 60.0

_TRANSLIT = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e",
    "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch",
    "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
}


def get_app_env() -> str:
    return os.getenv("APP_ENV", "development").strip().lower()


def is_demo_mode() -> bool:
    return os.getenv("DEMO_MODE", "true").strip().lower() == "true"


def get_jwt_secret() -> str:
    env_secret = os.getenv("JWT_SECRET_KEY", "").strip()
    if env_secret:
        return env_secret
    return _EPHEMERAL_DEV_SECRET


def check_security_env() -> None:
    app_env = get_app_env()
    if app_env == "production":
        if is_demo_mode():
            raise RuntimeError("SECURITY VIOLATION: DEMO_MODE=true is forbidden in production")
        env_secret = os.getenv("JWT_SECRET_KEY", "").strip()
        if len(env_secret) < 32:
            raise RuntimeError("SECURITY VIOLATION: JWT_SECRET_KEY must be >= 32 chars in production")


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode((data + padding).encode("ascii"))


def create_hs256_jwt(payload: dict[str, Any]) -> str:
    header = {"alg": "HS256", "typ": "JWT"}
    h_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    p_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{h_b64}.{p_b64}".encode("ascii")
    sig = hmac.new(get_jwt_secret().encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{h_b64}.{p_b64}.{_b64url_encode(sig)}"


def decode_hs256_jwt(token: str) -> dict[str, Any]:
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Invalid token structure")
    h_b64, p_b64, s_b64 = parts
    header = json.loads(_b64url_decode(h_b64))
    if header.get("alg") != "HS256":
        raise ValueError("Unsupported JWT algorithm")
    signing_input = f"{h_b64}.{p_b64}".encode("ascii")
    expected_sig = hmac.new(get_jwt_secret().encode("utf-8"), signing_input, hashlib.sha256).digest()
    actual_sig = _b64url_decode(s_b64)
    if not hmac.compare_digest(expected_sig, actual_sig):
        raise ValueError("Invalid JWT signature")
    payload = json.loads(_b64url_decode(p_b64))
    if int(payload.get("exp", 0)) < int(time.time()):
        raise ValueError("Token expired")
    return payload


def check_rate_limit(ip_address: str) -> None:
    now = time.monotonic()
    q = _LOGIN_ATTEMPTS[ip_address]
    while q and now - q[0] > RATE_LIMIT_WINDOW_SEC:
        q.popleft()
    if len(q) >= RATE_LIMIT_MAX:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Слишком много попыток входа. Повторите через минуту.",
        )
    q.append(now)


def reset_rate_limit_for_tests() -> None:
    _LOGIN_ATTEMPTS.clear()


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt(rounds=10)).decode("utf-8")


def _derive_csrf_for_jti(jti: str) -> str:
    return hmac.new(
        get_jwt_secret().encode("utf-8"),
        f"csrf:{jti}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()[:32]


def set_auth_cookies(response: Response, user_row: sqlite3.Row) -> str:
    now_ts = int(time.time())
    jti = str(uuid.uuid4())
    payload = {
        "uid": user_row["user_id"],
        "sub": user_row["username"],
        "role": user_row["role"],
        "jti": jti,
        "iat": now_ts,
        "exp": now_ts + TOKEN_TTL_SECONDS,
    }
    jwt_token = create_hs256_jwt(payload)
    csrf_token = _derive_csrf_for_jti(jti)
    is_prod = get_app_env() == "production"

    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=jwt_token,
        httponly=True,
        samesite="strict",
        secure=is_prod,
        max_age=TOKEN_TTL_SECONDS,
        path="/",
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,
        samesite="strict",
        secure=is_prod,
        max_age=TOKEN_TTL_SECONDS,
        path="/",
    )
    return jti


def clear_auth_cookies(response: Response) -> None:
    is_prod = get_app_env() == "production"
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/", samesite="strict", secure=is_prod)
    response.delete_cookie(key=CSRF_COOKIE_NAME, path="/", samesite="strict", secure=is_prod)


def verify_csrf(request: Request, jti: str | None = None) -> None:
    if request.method in ("POST", "PATCH", "PUT", "DELETE"):
        cookie_csrf = request.cookies.get(CSRF_COOKIE_NAME, "")
        header_csrf = request.headers.get("X-CSRF-Token", "")
        if not cookie_csrf or not header_csrf:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="CSRF token missing",
            )
        if not hmac.compare_digest(cookie_csrf, header_csrf):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="CSRF token mismatch",
            )
        if jti is None:
            token = request.cookies.get(SESSION_COOKIE_NAME)
            if not token:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Session missing for CSRF",
                )
            try:
                jti = decode_hs256_jwt(token).get("jti")
            except Exception:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Invalid session for CSRF",
                )
        if not jti or not hmac.compare_digest(header_csrf, _derive_csrf_for_jti(str(jti))):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="CSRF session binding mismatch",
            )


def get_current_user(request: Request) -> dict[str, Any]:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Необходима авторизация",
        )
    try:
        payload = decode_hs256_jwt(token)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Сессия недействительна или истекла",
        )

    uid = payload.get("uid")
    username = payload.get("sub")
    jti = payload.get("jti")
    if not uid or not username or not jti:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    with get_connection() as con:
        revoked = con.execute(
            "SELECT 1 FROM revoked_sessions WHERE jti = ?", (jti,)
        ).fetchone()
        if revoked:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Сессия завершена",
            )
        user = con.execute(
            """
            SELECT user_id, username, role, full_name, clinic_title, age, gender
            FROM users WHERE user_id = ? AND username = ?
            """,
            (uid, username),
        ).fetchone()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Пользователь не найден",
            )
        return {
            "user_id": user["user_id"],
            "username": user["username"],
            "role": user["role"],
            "full_name": user["full_name"],
            "clinic_title": user["clinic_title"] or "Администратор",
            "age": user["age"],
            "gender": user["gender"],
            "jti": jti,
            "exp": payload.get("exp"),
        }


def require_auth(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    if user["role"] not in ("admin", "registrar", "superadmin"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Недостаточно прав")
    return user


def require_superadmin(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    if user["role"] != "superadmin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Доступно только суперадминистратору",
        )
    return user


def _translit(text: str) -> str:
    out = []
    for ch in text.lower():
        if ch in _TRANSLIT:
            out.append(_TRANSLIT[ch])
        elif ch.isascii() and ch.isalnum():
            out.append(ch)
    return "".join(out)


def generate_staff_login(full_name: str, existing_usernames: set[str]) -> str:
    """Generate login like ivanova.EP from 'Иванова Елена Петровна'."""
    parts = [p.strip() for p in full_name.strip().split() if p.strip()]
    surname = _translit(parts[0]) if parts else "staff"
    if not surname:
        surname = "staff"
    initials = "".join(_translit(p[0]).upper() for p in parts[1:3] if p)
    base = f"{surname}.{initials}" if initials else surname
    candidate = base
    idx = 2
    while candidate in existing_usernames:
        candidate = f"{base}{idx}"
        idx += 1
    return candidate


def generate_staff_password(length: int = 12) -> str:
    alphabet = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789!@#$"
    return "".join(secrets.choice(alphabet) for _ in range(length))


def revoke_session_jti(jti: str, exp: int | None) -> None:
    expires_at = datetime.fromtimestamp(exp or int(time.time()), tz=timezone.utc).isoformat()
    with get_connection() as con:
        con.execute(
            "INSERT OR IGNORE INTO revoked_sessions (jti, expires_at) VALUES (?, ?)",
            (jti, expires_at),
        )
        con.commit()
