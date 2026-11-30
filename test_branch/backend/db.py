"""Database connection, parameterized helpers, audit log, and baseline reset."""
from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

BRANCH_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BRANCH_ROOT / "databases" / "crm.db"
BASELINE_DB_PATH = BRANCH_ROOT / "databases" / "crm_baseline.db"


def get_db_path() -> Path:
    return Path(os.getenv("TEST_BRANCH_DB_PATH", str(DEFAULT_DB_PATH)))


def get_baseline_path() -> Path:
    return Path(os.getenv("TEST_BRANCH_BASELINE_DB_PATH", str(BASELINE_DB_PATH)))


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    db_path = get_db_path()
    con = sqlite3.connect(str(db_path), timeout=15.0, check_same_thread=False)
    con.row_factory = sqlite3.Row
    try:
        yield con
    finally:
        con.close()


def format_patient_phone(patient_id: int, stored_phone: str | None) -> str:
    if stored_phone and stored_phone.strip():
        return stored_phone.strip()
    return f"+7 (9**) ***-{patient_id % 10000:04d}"


def write_audit_log(
    con: sqlite3.Connection,
    *,
    username: str,
    role: str,
    action: str,
    resource_id: str,
    ip_address: str,
) -> None:
    ts = datetime.now(timezone.utc).isoformat()
    con.execute(
        """
        INSERT INTO audit_log (ts, username, role, action, resource_id, ip_address)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (ts, username, role, action, resource_id, ip_address),
    )


def reset_demo_data(con: sqlite3.Connection) -> dict[str, int]:
    """Restore clinical tables and queue from crm_baseline.db inside one transaction."""
    baseline_path = get_baseline_path()
    if not baseline_path.exists():
        raise FileNotFoundError(f"Baseline database not found: {baseline_path}")

    tables = ["patients", "visits", "visit_items", "patient_analytics", "contact_queue"]
    cur = con.cursor()
    cur.execute("ATTACH DATABASE ? AS baseline", (str(baseline_path),))
    try:
        cur.execute("BEGIN")
        for tbl in tables:
            cur.execute(f"DELETE FROM main.{tbl}")
            cols = [
                r[1] for r in cur.execute(f"PRAGMA baseline.table_info({tbl})").fetchall()
            ]
            col_list = ", ".join(cols)
            cur.execute(
                f"INSERT INTO main.{tbl} ({col_list}) SELECT {col_list} FROM baseline.{tbl}"
            )
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        cur.execute("DETACH DATABASE baseline")

    patients_count = cur.execute("SELECT COUNT(*) FROM patients").fetchone()[0]
    queue_count = cur.execute("SELECT COUNT(*) FROM contact_queue").fetchone()[0]
    return {"patients": patients_count, "contact_queue": queue_count}
