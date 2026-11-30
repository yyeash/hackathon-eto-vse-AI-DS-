"""Initialize and migrate isolated databases for test_branch/."""
from __future__ import annotations

import os
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import bcrypt

BRANCH_ROOT = Path(__file__).resolve().parent
REPO_ROOT = BRANCH_ROOT.parent
SRC_DB = REPO_ROOT / "databases" / "crm.db"
DB_DIR = BRANCH_ROOT / "databases"
WORK_DB = DB_DIR / "crm.db"
BASE_DB = DB_DIR / "crm_baseline.db"


def _ensure_column(cur: sqlite3.Cursor, table: str, column: str, col_def: str) -> None:
    cols = {row[1] for row in cur.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in cols:
        cur.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_def}")


def _hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt(rounds=10)).decode("utf-8")


def _upsert_user(
    cur: sqlite3.Cursor,
    *,
    username: str,
    plain_password: str,
    role: str,
    full_name: str,
    clinic_title: str,
    age: int,
    gender: str,
) -> None:
    now = datetime.now(timezone.utc).isoformat()
    pw_hash = _hash_password(plain_password)
    existing = cur.execute(
        "SELECT user_id FROM users WHERE username = ?", (username,)
    ).fetchone()
    if existing:
        cur.execute(
            """
            UPDATE users
            SET password_hash = ?, role = ?, full_name = ?, clinic_title = ?, age = ?, gender = ?
            WHERE username = ?
            """,
            (pw_hash, role, full_name, clinic_title, age, gender, username),
        )
    else:
        cur.execute(
            """
            INSERT INTO users (username, password_hash, role, full_name, clinic_title, age, gender, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (username, pw_hash, role, full_name, clinic_title, age, gender, now),
        )


def migrate_db(db_path: Path) -> None:
    con = sqlite3.connect(str(db_path))
    try:
        cur = con.cursor()
        _ensure_column(cur, "users", "clinic_title", "TEXT DEFAULT 'Администратор'")
        _ensure_column(cur, "users", "age", "INTEGER")
        _ensure_column(cur, "users", "gender", "TEXT")

        _ensure_column(cur, "patients", "age", "INTEGER")
        _ensure_column(cur, "patients", "phone", "TEXT")

        _ensure_column(cur, "contact_queue", "call_attempts", "INTEGER DEFAULT 0")

        # Обезличенные аналитические SQL VIEW внутри SQLite (без ПДн по 152-ФЗ)
        cur.execute("DROP VIEW IF EXISTS v_analytics_patients;")
        cur.execute("DROP VIEW IF EXISTS v_analytics_visits;")
        cur.execute("DROP VIEW IF EXISTS v_analytics_visit_items;")
        cur.execute("DROP VIEW IF EXISTS v_analytics_patient_analytics;")
        cur.execute("DROP VIEW IF EXISTS v_analytics_contact_queue;")

        cur.execute("CREATE VIEW v_analytics_patients AS SELECT patient_id, gender FROM patients;")
        cur.execute(
            "CREATE VIEW v_analytics_visits AS SELECT visit_id, patient_id, visit_date, warehouse, total_amount, services_count, has_paid_services FROM visits;"
        )
        cur.execute(
            "CREATE VIEW v_analytics_visit_items AS SELECT item_id, visit_id, service_name, doctor, quantity, price, line_total, stage_code, category FROM visit_items;"
        )
        cur.execute(
            "CREATE VIEW v_analytics_patient_analytics AS SELECT patient_id, gender, first_visit_date, last_visit_date, total_visits, paid_visits, ltv_revenue, avg_check, rfm_segment FROM patient_analytics;"
        )
        cur.execute(
            "CREATE VIEW v_analytics_contact_queue AS SELECT task_id, patient_id, visit_id, profile_type, trigger_code, target_event_date, scheduled_contact_date, advance_lead_days, priority_score, model_variant, confidence, status, created_at FROM contact_queue;"
        )

        app_env = os.getenv("APP_ENV", "development").lower()
        demo_mode = os.getenv("DEMO_MODE", "true").lower() == "true"

        if demo_mode and app_env != "production":
            _upsert_user(
                cur,
                username="admin",
                plain_password=os.getenv("DEMO_ADMIN_PASSWORD", "admin"),
                role="admin",
                full_name="Иванова Е.К.",
                clinic_title="Администратор",
                age=34,
                gender="Женский",
            )
            _upsert_user(
                cur,
                username=os.getenv("SUPERADMIN_USERNAME", "superadmin"),
                plain_password=os.getenv("SUPERADMIN_PASSWORD", "Bolognese53"),
                role="superadmin",
                full_name="Суперадминистратор",
                clinic_title="Руководитель",
                age=30,
                gender="Мужской",
            )
        con.commit()
    finally:
        con.close()


def init_test_databases(force_copy: bool = False) -> None:
    if not SRC_DB.exists():
        raise FileNotFoundError(f"Source database not found: {SRC_DB}")
    DB_DIR.mkdir(parents=True, exist_ok=True)
    if force_copy or not WORK_DB.exists():
        shutil.copy2(SRC_DB, WORK_DB)
    if force_copy or not BASE_DB.exists():
        shutil.copy2(SRC_DB, BASE_DB)

    migrate_db(WORK_DB)
    migrate_db(BASE_DB)
    print(f"Initialized test_branch DBs: {WORK_DB} & {BASE_DB}")


if __name__ == "__main__":
    init_test_databases(force_copy=True)
