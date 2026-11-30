import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import unittest

import bcrypt

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from engine.ai_pipeline import ClinicAIEngine
from engine.neural_classifier import TRAIN_CORPUS

CRM_DB = os.path.join(PROJECT_ROOT, "databases", "crm.db")
EVAL_JSON = os.path.join(PROJECT_ROOT, "data", "synthetic_eval_dataset.json")


class TestDatabasesAndEval(unittest.TestCase):
    def test_sqlite_crm_integrity_and_security_tables(self):
        self.assertTrue(os.path.exists(CRM_DB))
        con = sqlite3.connect(CRM_DB)
        cur = con.cursor()
        self.assertEqual(cur.execute("SELECT count(*) FROM patients").fetchone()[0], 1918)
        self.assertEqual(cur.execute("SELECT count(*) FROM visits").fetchone()[0], 8652)
        self.assertEqual(cur.execute("SELECT count(*) FROM visit_items").fetchone()[0], 12667)

        users = cur.execute("SELECT username, password_hash, role FROM users").fetchall()
        user_map = {u[0]: (u[1], u[2]) for u in users}
        self.assertIn("admin", user_map)
        self.assertIn("registrar", user_map)
        self.assertTrue(bcrypt.checkpw(b"admin", user_map["admin"][0].encode("utf-8")))
        self.assertTrue(bcrypt.checkpw(b"registrar", user_map["registrar"][0].encode("utf-8")))

        tables = {r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        for req in ("revoked_sessions", "audit_log", "contact_queue", "patient_analytics"):
            self.assertIn(req, tables)
        con.close()

    def test_sqlite_analytics_views_have_zero_pii_columns(self):
        self.assertTrue(os.path.exists(CRM_DB))
        con = sqlite3.connect(CRM_DB)
        forbidden = {
            "full_name",
            "last_name",
            "first_name",
            "comment",
            "author",
            "offer_text",
            "admin_call_script",
            "admin_notes",
        }
        views = (
            "v_analytics_patients",
            "v_analytics_visits",
            "v_analytics_visit_items",
            "v_analytics_patient_analytics",
            "v_analytics_contact_queue",
        )
        for view in views:
            cols = {r[1] for r in con.execute(f"PRAGMA table_info({view})").fetchall()}
            self.assertTrue(len(cols) > 0, f"Missing analytics view: {view}")
            self.assertEqual(cols & forbidden, set(), f"Found PII columns in {view}: {cols & forbidden}")
        con.close()

    def test_ai_pipeline_upsert_preserves_booked_status(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_db = os.path.join(tmpdir, "test_crm.db")
            shutil.copy2(CRM_DB, tmp_db)
            con = sqlite3.connect(tmp_db)
            con.execute("UPDATE contact_queue SET status = 'booked', admin_notes = 'PRESERVE_ME' WHERE task_id = 1")
            con.commit()
            con.close()

            ClinicAIEngine(db_path=tmp_db, mode="hybrid").process_and_queue_all_triggers()

            con = sqlite3.connect(tmp_db)
            row = con.execute("SELECT status, admin_notes FROM contact_queue WHERE task_id = 1").fetchone()
            con.close()
            self.assertEqual(row, ("booked", "PRESERVE_ME"))

    def test_synthetic_eval_100_cases_and_zero_train_leakage(self):
        self.assertTrue(os.path.exists(EVAL_JSON))
        with open(EVAL_JSON, "r", encoding="utf-8") as f:
            cases = json.load(f)
        self.assertEqual(len(cases), 100)

        def norm(s: str) -> str:
            return re.sub(r"\s+", " ", (s or "").lower().strip())

        train_texts = {norm(t.split("[SEP]")[0]) for t, _ in TRAIN_CORPUS if norm(t.split("[SEP]")[0])}
        eval_comments = {norm(c["comment"]) for c in cases if norm(c["comment"])}
        self.assertEqual(train_texts & eval_comments, set())


if __name__ == "__main__":
    unittest.main()
