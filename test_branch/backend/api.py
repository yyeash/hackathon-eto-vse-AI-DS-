"""All REST API endpoints for the test_branch Ilfa CRM Modular Monolith."""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status

from .auth import (
    check_rate_limit,
    clear_auth_cookies,
    decode_hs256_jwt,
    generate_staff_login,
    generate_staff_password,
    get_app_env,
    get_current_user,
    hash_password,
    is_demo_mode,
    require_auth,
    require_superadmin,
    revoke_session_jti,
    set_auth_cookies,
    verify_csrf,
    verify_password,
)
from .db import format_patient_phone, get_connection, reset_demo_data, write_audit_log
from .schemas import (
    ContactOutcome,
    ContactStatusPatchRequest,
    OfferGenerateRequest,
    PatientCreateRequest,
    LoginRequest,
    StaffCreateRequest,
)

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from engine.ai_pipeline import decline_fio_genitive  # noqa: E402
from engine.care_templates import CARE_TEMPLATES  # noqa: E402

router = APIRouter()

SEGMENT_LABELS = {
    "VIP": "VIP",
    "LOYAL": "Активные",
    "REGULAR": "Потенциальные",
    "ONE_TIME": "Потерянные",
}


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _audit(
    con: Any,
    request: Request,
    username: str,
    role: str,
    action: str,
    resource_id: str,
) -> None:
    write_audit_log(
        con,
        username=username,
        role=role,
        action=action,
        resource_id=resource_id,
        ip_address=_client_ip(request),
    )


def _infer_service_category(service_name: str) -> str:
    s = service_name.lower()
    if any(k in s for k in ("гигиен", "air flow", "ультразвук", "чистк")):
        return "Профгигиена"
    if any(k in s for k in ("имплант", "формироват", "фдм")):
        return "Имплантация"
    if any(k in s for k in ("коронк", "протез", "скан", "ортопед")):
        return "Ортопедия (протезирование)"
    if any(k in s for k in ("брекет", "ортодонт", "элайнер", "капп")):
        return "Ортодонтия"
    if any(k in s for k in ("кт", "томограф", "рентген", "снимок")):
        return "Диагностика"
    if any(k in s for k in ("удален", "хирург")):
        return "Хирургия (удаление)"
    if any(k in s for k in ("кариес", "пломб", "пульпит", "лечен", "канал")):
        return "Терапия"
    return "Консультация и прочее"


@router.post("/auth/login")
def login(payload: LoginRequest, request: Request, response: Response) -> dict[str, Any]:
    check_rate_limit(_client_ip(request))

    prior_token = request.cookies.get("session_token")
    if prior_token:
        try:
            prior_payload = decode_hs256_jwt(prior_token)
            if prior_payload.get("jti"):
                revoke_session_jti(prior_payload["jti"], prior_payload.get("exp"))
        except Exception:
            pass

    with get_connection() as con:

        user = con.execute(
            """
            SELECT user_id, username, password_hash, role, full_name, clinic_title, age, gender
            FROM users WHERE username = ?
            """,
            (payload.username.strip(),),
        ).fetchone()
        if not user or not verify_password(payload.password, user["password_hash"]):
            _audit(con, request, payload.username.strip(), "anonymous", "LOGIN_FAILED", payload.username.strip())
            con.commit()
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Неверный логин или пароль",
            )
        _audit(con, request, user["username"], user["role"], "LOGIN_SUCCESS", user["username"])
        con.commit()
        set_auth_cookies(response, user)
        return {
            "user": {
                "username": user["username"],
                "full_name": user["full_name"],
                "role": user["role"],
                "clinic_title": user["clinic_title"] or "Администратор",
                "age": user["age"],
                "gender": user["gender"],
            }
        }


@router.get("/auth/me")
def me(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return {
        "username": user["username"],
        "full_name": user["full_name"],
        "role": user["role"],
        "clinic_title": user["clinic_title"],
        "age": user["age"],
        "gender": user["gender"],
    }


@router.post("/auth/logout")
def logout(
    request: Request,
    response: Response,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    verify_csrf(request, jti=user["jti"])
    revoke_session_jti(user["jti"], user.get("exp"))
    with get_connection() as con:
        _audit(con, request, user["username"], user["role"], "LOGOUT", user["username"])
        con.commit()
    clear_auth_cookies(response)
    return {"ok": True}


def _resolve_dashboard_view(user: dict[str, Any]) -> str:
    title = (user.get("clinic_title") or "").strip()
    if user.get("role") == "superadmin" or title == "Руководитель":
        return "director"
    if title == "Администратор":
        return "administrator"
    return "doctor"


@router.get("/dashboard/summary")
def dashboard_summary(
    period: str = Query(default="all", pattern="^(30d|90d|12m|all)$"),
    user: dict[str, Any] = Depends(require_auth),
) -> dict[str, Any]:
    view = _resolve_dashboard_view(user)
    with get_connection() as con:
        cur = con.cursor()
        total_patients = cur.execute("SELECT COUNT(*) FROM patients").fetchone()[0]
        vip_count = cur.execute(
            "SELECT COUNT(*) FROM patient_analytics WHERE rfm_segment = 'VIP'"
        ).fetchone()[0]
        lost_patients_count = cur.execute(
            "SELECT COUNT(*) FROM patient_analytics WHERE total_visits = 1"
        ).fetchone()[0]
        returning_count = cur.execute(
            "SELECT COUNT(*) FROM patient_analytics WHERE total_visits > 1"
        ).fetchone()[0]

        return_rate_pct = round(
            (returning_count / total_patients * 100.0) if total_patients else 0.0, 1
        )

        # Segment distribution
        seg_rows = cur.execute(
            "SELECT rfm_segment, COUNT(*) as cnt FROM patient_analytics GROUP BY rfm_segment"
        ).fetchall()
        seg_map = {r["rfm_segment"]: r["cnt"] for r in seg_rows}
        segments = []
        for code in ("VIP", "LOYAL", "REGULAR", "ONE_TIME"):
            cnt = seg_map.get(code, 0)
            segments.append(
                {
                    "segment": code,
                    "label": SEGMENT_LABELS[code],
                    "count": cnt,
                    "pct": round((cnt / total_patients * 100.0) if total_patients else 0.0, 1),
                }
            )

        # Top 5 service categories
        total_items = cur.execute("SELECT COUNT(*) FROM visit_items").fetchone()[0] or 1
        cat_rows = cur.execute(
            """
            SELECT category, COUNT(*) as cnt
            FROM visit_items
            WHERE category IS NOT NULL AND category != ''
            GROUP BY category
            ORDER BY cnt DESC
            LIMIT 5
            """
        ).fetchall()
        top_services = [
            {
                "category": r["category"],
                "count": r["cnt"],
                "pct": round(r["cnt"] / total_items * 100.0, 1),
            }
            for r in cat_rows
        ]

        # AI Care Queue status & live efficiency metrics
        st_rows = cur.execute(
            "SELECT status, COUNT(*) as cnt FROM contact_queue GROUP BY status"
        ).fetchall()
        st_map = {r["status"]: r["cnt"] for r in st_rows}
        new_count = st_map.get("new", 0)
        booked_count = st_map.get("booked", 0)
        declined_count = st_map.get("declined", 0)
        no_answer_count = st_map.get("no_answer", 0)
        total_open = new_count + no_answer_count
        processed_count = booked_count + declined_count + no_answer_count
        total_queue_count = total_open + booked_count + declined_count
        conversion_pct = round(
            (booked_count / processed_count * 100.0) if processed_count else 0.0, 1
        )
        ai_efficiency = {
            "booked_count": booked_count,
            "declined_count": declined_count,
            "no_answer_count": no_answer_count,
            "processed_count": processed_count,
            "open_count": total_open,
            "total_queue_count": total_queue_count,
            "conversion_pct": conversion_pct,
        }

        vip_open = cur.execute(
            """
            SELECT COUNT(*)
            FROM contact_queue cq
            JOIN patient_analytics pa ON cq.patient_id = pa.patient_id
            WHERE cq.status IN ('new', 'no_answer') AND pa.rfm_segment = 'VIP'
            """
        ).fetchone()[0]

        trig_rows = cur.execute(
            """
            SELECT trigger_code, COUNT(*) as cnt
            FROM contact_queue
            WHERE status IN ('new', 'no_answer')
            GROUP BY trigger_code
            """
        ).fetchall()
        trig_map = {r["trigger_code"]: r["cnt"] for r in trig_rows}
        clinical_triggers = [
            {"code": "GINGIVA_FORMER", "label": "Формирователь десны (имплантация)", "count": trig_map.get("GINGIVA_FORMER", 0)},
            {"code": "CROWN_SCAN", "label": "Коронка / 3D-сканирование", "count": trig_map.get("CROWN_SCAN", 0)},
            {"code": "HYGIENE_RECALL", "label": "Плановая профгигиена", "count": trig_map.get("HYGIENE_RECALL", 0)},
            {"code": "ROUTINE_CHECKUP", "label": "Плановый профосмотр", "count": trig_map.get("ROUTINE_CHECKUP", 0)},
        ]

        if total_open == 0:
            action_card = {
                "state": "empty",
                "filter_key": "all_open",
                "title": "Заданий пока нет",
                "subtitle": "Все рассылки обработаны. Новые задачи появятся после свежих визитов.",
                "remaining_count": 0,
                "total_open_count": 0,
                "declined_count": declined_count,
            }
        elif vip_open > 0:
            action_card = {
                "state": "vip_priority",
                "filter_key": "vip",
                "title": f"{vip_open} VIP-пациентов ждут заботы",
                "subtitle": "Высокая ценность для клиники — приоритетная рассылка и запись на визит.",
                "remaining_count": vip_open,
                "total_open_count": total_open,
                "declined_count": declined_count,
            }
        elif trig_map.get("GINGIVA_FORMER", 0) > 0:
            cnt = trig_map["GINGIVA_FORMER"]
            action_card = {
                "state": "next_task",
                "filter_key": "GINGIVA_FORMER",
                "title": f"Новая задача: {cnt} пациентов на формирователь десны",
                "subtitle": "VIP-задания выполнены — переходим к следующему этапу имплантации.",
                "remaining_count": cnt,
                "total_open_count": total_open,
                "declined_count": declined_count,
            }
        elif trig_map.get("CROWN_SCAN", 0) > 0:
            cnt = trig_map["CROWN_SCAN"]
            action_card = {
                "state": "next_task",
                "filter_key": "CROWN_SCAN",
                "title": f"Новая задача: {cnt} пациентов на коронку / скан",
                "subtitle": "Завершение ортопедического лечения.",
                "remaining_count": cnt,
                "total_open_count": total_open,
                "declined_count": declined_count,
            }
        elif trig_map.get("HYGIENE_RECALL", 0) > 0:
            cnt = trig_map["HYGIENE_RECALL"]
            action_card = {
                "state": "next_task",
                "filter_key": "HYGIENE_RECALL",
                "title": f"Новая задача: {cnt} пациентов на профгигиену",
                "subtitle": "Плановый возврат на гигиену полости рта.",
                "remaining_count": cnt,
                "total_open_count": total_open,
                "declined_count": declined_count,
            }
        else:
            action_card = {
                "state": "remaining_users",
                "filter_key": "all_open",
                "title": f"Осталось сделать рассылку {total_open} пользователям",
                "subtitle": "Финальные персональные приглашения из очереди.",
                "remaining_count": total_open,
                "total_open_count": total_open,
                "declined_count": declined_count,
            }

        # Strict RBAC filtering: clinic revenue is NEVER exposed to receptionists or doctors
        if view == "director":
            total_revenue = cur.execute(
                "SELECT COALESCE(SUM(total_amount), 0) FROM visits"
            ).fetchone()[0]
            m_rows = cur.execute(
                """
                SELECT substr(visit_date, 1, 7) as m,
                       ROUND(SUM(total_amount), 0) as rev,
                       COUNT(*) as visits_cnt
                FROM visits
                WHERE visit_date IS NOT NULL AND length(visit_date) >= 7
                GROUP BY m
                ORDER BY m DESC
                LIMIT 12
                """
            ).fetchall()
            monthly_revenue = [
                {"month": r["m"], "revenue": r["rev"] or 0, "visits": r["visits_cnt"]}
                for r in reversed(m_rows)
            ]
            kpis = {
                "total_patients": total_patients,
                "vip_count": vip_count,
                "total_revenue": round(total_revenue, 0),
                "return_rate_pct": return_rate_pct,
                "lost_patients_count": lost_patients_count,
                "declined_special_approach_count": declined_count,
            }
        elif view == "administrator":
            monthly_revenue = []
            kpis = {
                "open_tasks_count": total_open,
                "booked_count": booked_count,
                "no_answer_count": no_answer_count,
                "declined_special_approach_count": declined_count,
                "total_patients": total_patients,
                "vip_count": vip_count,
            }
        else:  # doctor
            monthly_revenue = []
            unfinished_stages_count = trig_map.get("GINGIVA_FORMER", 0) + trig_map.get("CROWN_SCAN", 0)
            kpis = {
                "unfinished_stages_count": unfinished_stages_count,
                "booked_count": booked_count,
                "return_rate_pct": return_rate_pct,
                "total_patients": total_patients,
                "declined_special_approach_count": declined_count,
            }

        return {
            "period": period,
            "dashboard_view": view,
            "kpis": kpis,
            "segments": segments,
            "top_services": top_services,
            "monthly_revenue": monthly_revenue,
            "ai_efficiency": ai_efficiency,
            "clinical_triggers": clinical_triggers,
            "action_card": action_card,
        }


@router.get("/services/catalog")
def get_services_catalog(user: dict[str, Any] = Depends(require_auth)) -> dict[str, Any]:
    with get_connection() as con:
        svc_rows = con.execute(
            """
            SELECT service_name, category, COUNT(*) as cnt
            FROM visit_items
            WHERE service_name IS NOT NULL AND trim(service_name) != ''
            GROUP BY service_name, category
            ORDER BY cnt DESC
            LIMIT 60
            """
        ).fetchall()
        doc_rows = con.execute(
            """
            SELECT doctor, COUNT(*) as cnt
            FROM visit_items
            WHERE doctor IS NOT NULL AND trim(doctor) != ''
            GROUP BY doctor
            ORDER BY cnt DESC
            LIMIT 30
            """
        ).fetchall()
        return {
            "services": [
                {"service_name": r["service_name"], "category": r["category"]} for r in svc_rows
            ],
            "doctors": [r["doctor"] for r in doc_rows],
        }


@router.get("/patients")
def list_patients(
    q: str = Query(default="", max_length=100),
    segment: str = Query(default="ALL", pattern="^(ALL|VIP|LOYAL|REGULAR|ONE_TIME)$"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: dict[str, Any] = Depends(require_auth),
) -> dict[str, Any]:
    is_director = _resolve_dashboard_view(user) == "director"
    with get_connection() as con:
        where_clauses = ["1=1"]
        params: list[Any] = []
        if segment != "ALL":
            where_clauses.append("pa.rfm_segment = ?")
            params.append(segment)
        if q.strip():
            like_q = f"%{q.strip()}%"
            where_clauses.append("(p.full_name LIKE ? OR COALESCE(p.phone, '') LIKE ?)")
            params.extend([like_q, like_q])

        where_sql = " AND ".join(where_clauses)
        total = con.execute(
            f"""
            SELECT COUNT(*)
            FROM patients p
            LEFT JOIN patient_analytics pa ON p.patient_id = pa.patient_id
            WHERE {where_sql}
            """,
            tuple(params),
        ).fetchone()[0]

        rows = con.execute(
            f"""
            SELECT p.patient_id, p.full_name, p.gender, p.age, p.phone,
                   COALESCE(pa.rfm_segment, 'ONE_TIME') as rfm_segment,
                   pa.last_visit_date,
                   COALESCE(pa.ltv_revenue, 0) as ltv_revenue,
                   COALESCE(pa.total_visits, 0) as total_visits
            FROM patients p
            LEFT JOIN patient_analytics pa ON p.patient_id = pa.patient_id
            WHERE {where_sql}
            ORDER BY COALESCE(pa.last_visit_date, '') DESC, p.patient_id DESC
            LIMIT ? OFFSET ?
            """,
            tuple(params + [limit, offset]),
        ).fetchall()

        return {
            "total": total,
            "items": [
                {
                    "patient_id": r["patient_id"],
                    "full_name": r["full_name"],
                    "gender": r["gender"] or "Не указан",
                    "age": r["age"],
                    "phone": format_patient_phone(r["patient_id"], r["phone"]),
                    "rfm_segment": r["rfm_segment"],
                    "segment_label": SEGMENT_LABELS.get(r["rfm_segment"], "Потерянные"),
                    "last_visit_date": r["last_visit_date"],
                    "ltv_revenue": round(r["ltv_revenue"] or 0, 0) if is_director else None,
                    "total_visits": r["total_visits"],
                }
                for r in rows
            ],
        }


@router.get("/patients/{patient_id}")
def get_patient_detail(
    patient_id: int,
    request: Request,
    user: dict[str, Any] = Depends(require_auth),
) -> dict[str, Any]:
    is_director = _resolve_dashboard_view(user) == "director"
    with get_connection() as con:
        row = con.execute(
            """
            SELECT p.patient_id, p.full_name, p.gender, p.age, p.phone,
                   COALESCE(pa.rfm_segment, 'ONE_TIME') as rfm_segment,
                   pa.first_visit_date, pa.last_visit_date,
                   COALESCE(pa.total_visits, 0) as total_visits,
                   COALESCE(pa.ltv_revenue, 0) as ltv_revenue,
                   COALESCE(pa.avg_check, 0) as avg_check
            FROM patients p
            LEFT JOIN patient_analytics pa ON p.patient_id = pa.patient_id
            WHERE p.patient_id = ?
            """,
            (patient_id,),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Пациент не найден")

        _audit(con, request, user["username"], user["role"], "VIEW_PATIENT", str(patient_id))
        con.commit()

        visits = con.execute(
            """
            SELECT visit_id, visit_date, author, comment, total_amount, services_count
            FROM visits
            WHERE patient_id = ?
            ORDER BY visit_date DESC, visit_id DESC
            """,
            (patient_id,),
        ).fetchall()

        visit_list = []
        for v in visits:
            items = con.execute(
                """
                SELECT service_name, doctor, price, line_total, category
                FROM visit_items
                WHERE visit_id = ?
                """,
                (v["visit_id"],),
            ).fetchall()
            visit_list.append(
                {
                    "visit_id": v["visit_id"],
                    "visit_date": v["visit_date"],
                    "author": v["author"],
                    "comment": v["comment"] or "",
                    "total_amount": round(v["total_amount"] or 0, 0) if is_director else None,
                    "items": [dict(it) for it in items],
                }
            )

        recs = con.execute(
            """
            SELECT task_id, trigger_code, clinical_reason, profile_type, status, offer_text
            FROM contact_queue
            WHERE patient_id = ?
            ORDER BY priority_score DESC, task_id DESC
            LIMIT 3
            """,
            (patient_id,),
        ).fetchall()

        return {
            "patient": {
                "patient_id": row["patient_id"],
                "full_name": row["full_name"],
                "gender": row["gender"] or "Не указан",
                "age": row["age"],
                "phone": format_patient_phone(row["patient_id"], row["phone"]),
                "rfm_segment": row["rfm_segment"],
                "segment_label": SEGMENT_LABELS.get(row["rfm_segment"], "Потерянные"),
                "first_visit_date": row["first_visit_date"],
                "last_visit_date": row["last_visit_date"],
                "total_visits": row["total_visits"],
                "ltv_revenue": round(row["ltv_revenue"] or 0, 0) if is_director else None,
                "avg_check": round(row["avg_check"] or 0, 0) if is_director else None,
            },
            "visits": visit_list,
            "recommendations": [dict(r) for r in recs],
        }


@router.post("/patients", status_code=status.HTTP_201_CREATED)
def create_patient(
    payload: PatientCreateRequest,
    request: Request,
    user: dict[str, Any] = Depends(require_auth),
) -> dict[str, Any]:
    verify_csrf(request)
    parts = [p for p in payload.full_name.strip().split() if p]
    last_name = parts[0] if parts else payload.full_name.strip()
    first_name = parts[1] if len(parts) > 1 else ""
    now_iso = datetime.now(timezone.utc).isoformat()

    with get_connection() as con:
        cur = con.cursor()
        cur.execute(
            """
            INSERT INTO patients (full_name, last_name, first_name, gender, age, phone)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (payload.full_name.strip(), last_name, first_name, payload.gender, payload.age, payload.phone.strip()),
        )
        patient_id = cur.lastrowid

        total_visits = 0
        paid_visits = 0
        ltv_revenue = 0.0
        first_visit_date: Optional[str] = None
        last_visit_date: Optional[str] = None

        if payload.first_visit:
            fv = payload.first_visit
            total_visits = 1
            ltv_revenue = float(fv.amount)
            paid_visits = 1 if ltv_revenue > 0 else 0
            first_visit_date = fv.visit_date
            last_visit_date = fv.visit_date
            cur.execute(
                """
                INSERT INTO visits (
                    patient_id, visit_date, author, warehouse, comment,
                    total_amount, services_count, has_paid_services
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    patient_id,
                    fv.visit_date,
                    fv.doctor,
                    "Клиника Ильфа",
                    fv.comment.strip(),
                    ltv_revenue,
                    1,
                    paid_visits,
                ),
            )
            visit_id = cur.lastrowid
            cat = _infer_service_category(fv.service_name)
            cur.execute(
                """
                INSERT INTO visit_items (
                    visit_id, service_name, doctor, quantity, price, line_total, stage_code, category
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (visit_id, fv.service_name.strip(), fv.doctor.strip(), 1.0, ltv_revenue, ltv_revenue, "NEW", cat),
            )

        rfm_segment = "VIP" if ltv_revenue >= 50_000 else "ONE_TIME"
        cur.execute(
            """
            INSERT INTO patient_analytics (
                patient_id, full_name, gender, first_visit_date, last_visit_date,
                total_visits, paid_visits, ltv_revenue, avg_check, rfm_segment
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                patient_id,
                payload.full_name.strip(),
                payload.gender,
                first_visit_date,
                last_visit_date,
                total_visits,
                paid_visits,
                ltv_revenue,
                ltv_revenue,
                rfm_segment,
            ),
        )

        _audit(con, request, user["username"], user["role"], "CREATE_PATIENT", str(patient_id))
        con.commit()

        return {
            "patient": {
                "patient_id": patient_id,
                "full_name": payload.full_name.strip(),
                "gender": payload.gender,
                "age": payload.age,
                "phone": payload.phone.strip(),
                "rfm_segment": rfm_segment,
                "segment_label": SEGMENT_LABELS[rfm_segment],
                "ltv_revenue": round(ltv_revenue, 0),
                "total_visits": total_visits,
                "created_at": now_iso,
            }
        }


@router.get("/mailings/audiences")
def mailing_audiences(user: dict[str, Any] = Depends(require_auth)) -> dict[str, Any]:
    with get_connection() as con:
        cur = con.cursor()
        vip_open = cur.execute(
            """
            SELECT COUNT(*)
            FROM contact_queue cq
            JOIN patient_analytics pa ON cq.patient_id = pa.patient_id
            WHERE cq.status IN ('new', 'no_answer') AND pa.rfm_segment = 'VIP'
            """
        ).fetchone()[0]
        all_open = cur.execute(
            "SELECT COUNT(*) FROM contact_queue WHERE status IN ('new', 'no_answer')"
        ).fetchone()[0]
        declined = cur.execute(
            "SELECT COUNT(*) FROM contact_queue WHERE status = 'declined'"
        ).fetchone()[0]
        booked = cur.execute(
            "SELECT COUNT(*) FROM contact_queue WHERE status = 'booked'"
        ).fetchone()[0]
        trig_rows = cur.execute(
            """
            SELECT trigger_code, COUNT(*) as cnt
            FROM contact_queue
            WHERE status IN ('new', 'no_answer')
            GROUP BY trigger_code
            """
        ).fetchall()
        trig_map = {r["trigger_code"]: r["cnt"] for r in trig_rows}

        return {
            "audiences": [
                {"key": "vip", "label": "VIP-клиенты", "count": vip_open},
                {"key": "GINGIVA_FORMER", "label": "Формирователь десны", "count": trig_map.get("GINGIVA_FORMER", 0)},
                {"key": "CROWN_SCAN", "label": "Коронка / Сканирование", "count": trig_map.get("CROWN_SCAN", 0)},
                {"key": "HYGIENE_RECALL", "label": "Профгигиена", "count": trig_map.get("HYGIENE_RECALL", 0)},
                {"key": "ROUTINE_CHECKUP", "label": "Плановый осмотр", "count": trig_map.get("ROUTINE_CHECKUP", 0)},
                {"key": "all_open", "label": "Все активные задачи", "count": all_open},
            ],
            "declined_count": declined,
            "booked_count": booked,
        }


@router.get("/admin/queue")
def get_queue(
    audience: str = Query(default="vip", max_length=64),
    status_filter: str = Query(default="open", alias="status", pattern="^(open|declined|booked|all)$"),
    patient_id: Optional[int] = Query(default=None, ge=1),
    limit: int = Query(default=100, ge=1, le=300),
    user: dict[str, Any] = Depends(require_auth),
) -> dict[str, Any]:
    is_director = _resolve_dashboard_view(user) == "director"
    with get_connection() as con:
        where_clauses = ["1=1"]
        params: list[Any] = []

        if status_filter == "open":
            where_clauses.append("cq.status IN ('new', 'no_answer')")
        elif status_filter == "declined":
            where_clauses.append("cq.status = 'declined'")
        elif status_filter == "booked":
            where_clauses.append("cq.status = 'booked'")

        if patient_id is not None:
            where_clauses.append("cq.patient_id = ?")
            params.append(patient_id)
        elif audience == "vip":
            where_clauses.append("pa.rfm_segment = 'VIP'")
        elif audience in ("GINGIVA_FORMER", "CROWN_SCAN", "HYGIENE_RECALL", "ROUTINE_CHECKUP"):
            where_clauses.append("cq.trigger_code = ?")
            params.append(audience)

        where_sql = " AND ".join(where_clauses)
        rows = con.execute(
            f"""
            SELECT cq.task_id, cq.patient_id, cq.visit_id, cq.patient_name,
                   cq.profile_type, cq.trigger_code, cq.clinical_reason,
                   cq.target_event_date, cq.scheduled_contact_date,
                   cq.priority_score, cq.confidence, cq.offer_text,
                   cq.admin_call_script, cq.status, cq.appointment_date,
                   cq.admin_notes, COALESCE(cq.call_attempts, 0) as call_attempts,
                   p.phone, p.gender, p.age,
                   COALESCE(pa.rfm_segment, 'ONE_TIME') as rfm_segment,
                   COALESCE(pa.ltv_revenue, 0) as ltv_revenue
            FROM contact_queue cq
            JOIN patients p ON cq.patient_id = p.patient_id
            LEFT JOIN patient_analytics pa ON cq.patient_id = pa.patient_id
            WHERE {where_sql}
            ORDER BY cq.priority_score DESC, cq.task_id ASC
            LIMIT ?
            """,
            tuple(params + [limit]),
        ).fetchall()

        tasks = []
        for r in rows:
            d = dict(r)
            d["phone"] = format_patient_phone(r["patient_id"], r["phone"])
            d["ltv_revenue"] = round(r["ltv_revenue"] or 0, 0) if is_director else None
            tasks.append(d)

        return {"audience": audience, "total_tasks": len(tasks), "tasks": tasks}


@router.post("/offers/generate")
def regenerate_offer(
    payload: OfferGenerateRequest,
    request: Request,
    user: dict[str, Any] = Depends(require_auth),
) -> dict[str, Any]:
    verify_csrf(request)
    with get_connection() as con:
        patient = con.execute(
            "SELECT patient_id, full_name FROM patients WHERE patient_id = ?",
            (payload.patient_id,),
        ).fetchone()
        if not patient:
            raise HTTPException(status_code=404, detail="Пациент не найден")

        task = con.execute(
            """
            SELECT task_id, profile_type, trigger_code, clinical_reason, visit_id
            FROM contact_queue
            WHERE patient_id = ?
            ORDER BY task_id DESC
            LIMIT 1
            """,
            (payload.patient_id,),
        ).fetchone()

        profile = (
            payload.profile_type.value
            if payload.profile_type
            else (task["profile_type"] if task else "unfinished_treatment")
        )
        trigger = (
            payload.trigger_code
            or (task["trigger_code"] if task else "ROUTINE_CHECKUP")
        )

        # Lookup doctor from latest visit_items
        doc_row = con.execute(
            """
            SELECT vi.doctor
            FROM visit_items vi
            JOIN visits v ON vi.visit_id = v.visit_id
            WHERE v.patient_id = ? AND vi.doctor IS NOT NULL AND vi.doctor != ''
            ORDER BY v.visit_date DESC
            LIMIT 1
            """,
            (payload.patient_id,),
        ).fetchone()
        doctor_name = doc_row["doctor"] if doc_row else "лечащего врача"

        profile_templates = CARE_TEMPLATES.get(profile, CARE_TEMPLATES["unfinished_treatment"])
        candidate_templates = []
        if trigger in profile_templates:
            candidate_templates.append(profile_templates[trigger])
        for tpl_text in profile_templates.values():
            if tpl_text not in candidate_templates:
                candidate_templates.append(tpl_text)
        for p_dict in CARE_TEMPLATES.values():
            for tpl_text in p_dict.values():
                if tpl_text not in candidate_templates:
                    candidate_templates.append(tpl_text)

        tpl = candidate_templates[payload.variant_index % len(candidate_templates)]

        parts = patient["full_name"].split()
        is_synthetic = patient["full_name"].startswith("Фамилия ")
        patient_first = parts[1] if (len(parts) > 1 and not is_synthetic) else ""
        if is_synthetic or not patient_first or patient_first == "Здравствуйте":
            greeting = "Здравствуйте!"
        else:
            greeting = f"{patient_first}, здравствуйте"
        admin_name = user.get("full_name") or "Анна"
        reason_text = task["clinical_reason"] if task else "Плановый визит заботы"
        doctor_gen = decline_fio_genitive(doctor_name)

        offer_text = tpl.format(
            greeting=greeting,
            admin_name=admin_name,
            doctor_name=doctor_gen,
            stage_detail=reason_text,
        )
        call_script = (
            f"1. Поприветствуйте пациента ({greeting}). "
            f"2. Повод: {reason_text}. "
            f"3. Предложите удобное время к {doctor_gen}."
        )

        return {
            "patient_id": payload.patient_id,
            "profile_type": profile,
            "trigger_code": trigger,
            "offer_text": offer_text,
            "admin_call_script": call_script,
        }


@router.patch("/contacts/{task_id}")
def update_contact_status(
    task_id: int,
    payload: ContactStatusPatchRequest,
    request: Request,
    user: dict[str, Any] = Depends(require_auth),
) -> dict[str, Any]:
    verify_csrf(request)
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_connection() as con:
        task = con.execute(
            """
            SELECT task_id, status, appointment_date, admin_notes,
                   COALESCE(call_attempts, 0) as call_attempts
            FROM contact_queue WHERE task_id = ?
            """,
            (task_id,),
        ).fetchone()
        if not task:
            raise HTTPException(status_code=404, detail="Задача не найдена")

        new_attempts = task["call_attempts"] + (1 if payload.status == ContactOutcome.NO_ANSWER else 0)
        appointment_date = (
            payload.appointment_date
            if payload.appointment_date is not None
            else task["appointment_date"]
        )
        admin_notes = (
            payload.admin_notes
            if payload.admin_notes is not None
            else task["admin_notes"]
        )
        con.execute(
            """
            UPDATE contact_queue
            SET status = ?, appointment_date = ?, admin_notes = ?,
                call_attempts = ?, updated_at = ?
            WHERE task_id = ?
            """,
            (
                payload.status.value,
                appointment_date,
                admin_notes,
                new_attempts,
                now_iso,
                task_id,
            ),
        )
        _audit(con, request, user["username"], user["role"], "UPDATE_CONTACT", f"{task_id}:{payload.status.value}")
        con.commit()
        return {
            "task_id": task_id,
            "status": payload.status.value,
            "call_attempts": new_attempts,
            "updated_at": now_iso,
        }


@router.get("/admin/users")
def list_staff_users(user: dict[str, Any] = Depends(require_superadmin)) -> dict[str, Any]:
    with get_connection() as con:
        rows = con.execute(
            """
            SELECT user_id, username, role, full_name, clinic_title, age, gender, created_at
            FROM users
            ORDER BY user_id ASC
            """
        ).fetchall()
        return {"users": [dict(r) for r in rows]}


@router.post("/admin/users", status_code=status.HTTP_201_CREATED)
def create_staff_user(
    payload: StaffCreateRequest,
    request: Request,
    user: dict[str, Any] = Depends(require_superadmin),
) -> dict[str, Any]:
    verify_csrf(request)
    with get_connection() as con:
        existing = {
            r["username"]
            for r in con.execute("SELECT username FROM users").fetchall()
        }
        new_username = generate_staff_login(payload.full_name, existing)
        raw_password = generate_staff_password()
        pw_hash = hash_password(raw_password)
        role = "registrar"
        now_iso = datetime.now(timezone.utc).isoformat()

        con.execute(
            """
            INSERT INTO users (username, password_hash, role, full_name, clinic_title, age, gender, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                new_username,
                pw_hash,
                role,
                payload.full_name.strip(),
                payload.clinic_title.value,
                payload.age,
                payload.gender,
                now_iso,
            ),
        )
        _audit(con, request, user["username"], user["role"], "CREATE_STAFF_USER", new_username)
        con.commit()

        return {
            "user": {
                "username": new_username,
                "generated_password": raw_password,
                "role": role,
                "full_name": payload.full_name.strip(),
                "clinic_title": payload.clinic_title.value,
                "age": payload.age,
                "gender": payload.gender,
            }
        }


@router.delete("/admin/users/{username}")
def delete_staff_user(
    username: str,
    request: Request,
    user: dict[str, Any] = Depends(require_superadmin),
) -> dict[str, Any]:
    verify_csrf(request)
    target = username.strip()
    if target == user["username"]:
        raise HTTPException(status_code=400, detail="Нельзя удалить собственный аккаунт суперадмина")

    with get_connection() as con:
        row = con.execute(
            "SELECT user_id, role FROM users WHERE username = ?", (target,)
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Пользователь с таким логином не найден")

        con.execute("DELETE FROM users WHERE username = ?", (target,))
        _audit(con, request, user["username"], user["role"], "DELETE_STAFF_USER", target)
        con.commit()
        return {"ok": True, "deleted_username": target}


@router.post("/admin/reset-demo")
def reset_demo(
    request: Request,
    user: dict[str, Any] = Depends(require_superadmin),
) -> dict[str, Any]:
    if get_app_env() == "production" or not is_demo_mode():
        raise HTTPException(status_code=403, detail="Демо-сброс отключён в production")
    verify_csrf(request)
    with get_connection() as con:
        counts = reset_demo_data(con)
        _audit(con, request, user["username"], user["role"], "RESET_DEMO_DATA", "crm.db")
        con.commit()
        return {"ok": True, "restored": counts}
