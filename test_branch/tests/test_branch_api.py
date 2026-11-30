"""Integration tests for test_branch FastAPI backend and DB isolation."""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

BRANCH_ROOT = Path(__file__).resolve().parent.parent
if str(BRANCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BRANCH_ROOT))

from backend.auth import reset_rate_limit_for_tests  # noqa: E402
from backend.main import app  # noqa: E402


class TestBranchApi(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.work_db = Path(self.tmp_dir.name) / "crm.db"
        self.base_db = Path(self.tmp_dir.name) / "crm_baseline.db"
        shutil.copy2(BRANCH_ROOT / "databases" / "crm.db", self.work_db)
        shutil.copy2(BRANCH_ROOT / "databases" / "crm_baseline.db", self.base_db)
        os.environ["TEST_BRANCH_DB_PATH"] = str(self.work_db)
        os.environ["TEST_BRANCH_BASELINE_DB_PATH"] = str(self.base_db)
        reset_rate_limit_for_tests()
        self.client = TestClient(app)

    def tearDown(self) -> None:
        self.client.close()
        self.tmp_dir.cleanup()
        os.environ.pop("TEST_BRANCH_DB_PATH", None)
        os.environ.pop("TEST_BRANCH_BASELINE_DB_PATH", None)

    def _login(self, username: str, password: str) -> str:
        res = self.client.post("/api/auth/login", json={"username": username, "password": password})
        self.assertEqual(res.status_code, 200, res.text)
        csrf = res.cookies.get("csrf_token") or self.client.cookies.get("csrf_token")
        self.assertTrue(csrf)
        return csrf

    def test_auth_admin_and_rbac(self) -> None:
        r_unauth = self.client.get("/api/dashboard/summary")
        self.assertEqual(r_unauth.status_code, 401)

        csrf = self._login("admin", "admin")
        me = self.client.get("/api/auth/me")
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()["full_name"], "Иванова Е.К.")

        r_forbidden = self.client.get("/api/admin/users")
        self.assertEqual(r_forbidden.status_code, 403)

        r_out = self.client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf})
        self.assertEqual(r_out.status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

    def test_csrf_enforced_and_new_patient_updates_kpis(self) -> None:
        csrf = self._login("superadmin", "Bolognese53")
        before = self.client.get("/api/dashboard/summary").json()
        before_count = before["kpis"]["total_patients"]
        before_rev = before["kpis"]["total_revenue"]

        r_no_csrf = self.client.post(
            "/api/patients",
            json={
                "full_name": "Тестова Мария Ивановна",
                "gender": "Женский",
                "age": 28,
                "phone": "+7 (999) 111-22-33",
            },
        )
        self.assertEqual(r_no_csrf.status_code, 403)

        r_ok = self.client.post(
            "/api/patients",
            headers={"X-CSRF-Token": csrf},
            json={
                "full_name": "Тестова Мария Ивановна",
                "gender": "Женский",
                "age": 28,
                "phone": "+7 (999) 111-22-33",
                "first_visit": {
                    "visit_date": "2026-11-25",
                    "service_name": "Профессиональная гигиена полости рта",
                    "doctor": "Смирнова О.А.",
                    "amount": 15000,
                    "comment": "Контроль через 6 мес",
                },
            },
        )
        self.assertEqual(r_ok.status_code, 201, r_ok.text)
        after = self.client.get("/api/dashboard/summary").json()
        self.assertEqual(after["kpis"]["total_patients"], before_count + 1)
        self.assertEqual(after["kpis"]["total_revenue"], before_rev + 15000)

    def test_mailing_three_outcomes(self) -> None:
        csrf = self._login("admin", "admin")
        q_before = self.client.get("/api/admin/queue?audience=vip&status=open").json()
        self.assertGreaterEqual(q_before["total_tasks"], 3)
        t1, t2, t3 = q_before["tasks"][:3]

        r1 = self.client.patch(
            f"/api/contacts/{t1['task_id']}",
            headers={"X-CSRF-Token": csrf},
            json={"status": "booked"},
        )
        self.assertEqual(r1.status_code, 200)

        r2 = self.client.patch(
            f"/api/contacts/{t2['task_id']}",
            headers={"X-CSRF-Token": csrf},
            json={"status": "declined"},
        )
        self.assertEqual(r2.status_code, 200)

        r3 = self.client.patch(
            f"/api/contacts/{t3['task_id']}",
            headers={"X-CSRF-Token": csrf},
            json={"status": "no_answer"},
        )
        self.assertEqual(r3.status_code, 200)
        self.assertEqual(r3.json()["call_attempts"], 1)

        q_declined = self.client.get("/api/admin/queue?status=declined").json()
        self.assertTrue(any(t["task_id"] == t2["task_id"] for t in q_declined["tasks"]))

    def test_regenerate_offer_variants(self) -> None:
        csrf = self._login("admin", "admin")
        q = self.client.get("/api/admin/queue?audience=vip&status=open").json()
        task = q["tasks"][0]
        r0 = self.client.post(
            "/api/offers/generate",
            headers={"X-CSRF-Token": csrf},
            json={
                "patient_id": task["patient_id"],
                "profile_type": task["profile_type"],
                "trigger_code": task["trigger_code"],
                "variant_index": 0,
            },
        )
        self.assertEqual(r0.status_code, 200, r0.text)
        r1 = self.client.post(
            "/api/offers/generate",
            headers={"X-CSRF-Token": csrf},
            json={
                "patient_id": task["patient_id"],
                "profile_type": task["profile_type"],
                "trigger_code": task["trigger_code"],
                "variant_index": 1,
            },
        )
        self.assertEqual(r1.status_code, 200, r1.text)
        self.assertTrue(len(r0.json()["offer_text"]) > 20)
        self.assertNotEqual(r0.json()["offer_text"], r1.json()["offer_text"])

    def test_superadmin_staff_crud_and_reset_demo(self) -> None:
        csrf_admin = self._login("admin", "admin")
        before_patients = self.client.get("/api/dashboard/summary").json()["kpis"]["total_patients"]
        self.client.post(
            "/api/patients",
            headers={"X-CSRF-Token": csrf_admin},
            json={
                "full_name": "Временный Клиент Тест",
                "gender": "Мужской",
                "age": 40,
                "phone": "+7 (900) 000-00-01",
            },
        )
        self.assertEqual(
            self.client.get("/api/dashboard/summary").json()["kpis"]["total_patients"],
            before_patients + 1,
        )
        self.client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf_admin})

        csrf_sa = self._login("superadmin", "Bolognese53")

        r_create = self.client.post(
            "/api/admin/users",
            headers={"X-CSRF-Token": csrf_sa},
            json={
                "full_name": "Иванова Елена Петровна",
                "clinic_title": "Ортодонт",
                "age": 31,
                "gender": "Женский",
            },
        )
        self.assertEqual(r_create.status_code, 201, r_create.text)
        created_login = r_create.json()["user"]["username"]
        self.assertEqual(created_login, "ivanova.EP")
        self.assertGreaterEqual(len(r_create.json()["user"]["generated_password"]), 12)

        r_del = self.client.delete(
            f"/api/admin/users/{created_login}",
            headers={"X-CSRF-Token": csrf_sa},
        )
        self.assertEqual(r_del.status_code, 200)

        r_reset = self.client.post("/api/admin/reset-demo", headers={"X-CSRF-Token": csrf_sa})
        self.assertEqual(r_reset.status_code, 200)
        self.assertEqual(
            self.client.get("/api/dashboard/summary").json()["kpis"]["total_patients"],
            before_patients,
        )

    def test_role_based_dashboard_hides_revenue_from_admin_and_doctor(self) -> None:
        csrf_adm = self._login("admin", "admin")
        adm_sum = self.client.get("/api/dashboard/summary").json()
        self.assertEqual(adm_sum["dashboard_view"], "administrator")
        self.assertNotIn("total_revenue", adm_sum["kpis"])
        self.assertEqual(adm_sum["monthly_revenue"], [])
        self.assertIn("open_tasks_count", adm_sum["kpis"])
        adm_patients = self.client.get("/api/patients?limit=5").json()
        self.assertTrue(len(adm_patients["items"]) > 0)
        self.assertIsNone(adm_patients["items"][0]["ltv_revenue"])
        self.client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf_adm})

        csrf_sa = self._login("superadmin", "Bolognese53")
        dir_sum = self.client.get("/api/dashboard/summary").json()
        self.assertEqual(dir_sum["dashboard_view"], "director")
        self.assertGreater(dir_sum["kpis"]["total_revenue"], 0)
        self.assertTrue(len(dir_sum["monthly_revenue"]) > 0)
        self.assertIn("conversion_pct", dir_sum["ai_efficiency"])
        dir_patients = self.client.get("/api/patients?limit=5").json()
        self.assertTrue(len(dir_patients["items"]) > 0)
        self.assertIsInstance(dir_patients["items"][0]["ltv_revenue"], (int, float))

        r_rec = self.client.post(
            "/api/admin/users",
            headers={"X-CSRF-Token": csrf_sa},
            json={"full_name": "Смирнова Анна Игоревна", "clinic_title": "Администратор", "age": 27, "gender": "Женский"},
        )
        self.assertEqual(r_rec.status_code, 201)
        rec_creds = r_rec.json()["user"]

        r_doc = self.client.post(
            "/api/admin/users",
            headers={"X-CSRF-Token": csrf_sa},
            json={"full_name": "Волков Олег Викторович", "clinic_title": "Стоматолог", "age": 38, "gender": "Мужской"},
        )
        self.assertEqual(r_doc.status_code, 201)
        doc_creds = r_doc.json()["user"]
        self.client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf_sa})

        csrf_rec = self._login(rec_creds["username"], rec_creds["generated_password"])
        rec_sum = self.client.get("/api/dashboard/summary").json()
        self.assertEqual(rec_sum["dashboard_view"], "administrator")
        self.assertNotIn("total_revenue", rec_sum["kpis"])
        self.assertEqual(rec_sum["monthly_revenue"], [])
        self.assertIn("open_tasks_count", rec_sum["kpis"])
        self.client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf_rec})

        csrf_doc = self._login(doc_creds["username"], doc_creds["generated_password"])
        doc_sum = self.client.get("/api/dashboard/summary").json()
        self.assertEqual(doc_sum["dashboard_view"], "doctor")
        self.assertNotIn("total_revenue", doc_sum["kpis"])
        self.assertEqual(doc_sum["monthly_revenue"], [])
        self.assertIn("unfinished_stages_count", doc_sum["kpis"])
        self.assertTrue(len(doc_sum["clinical_triggers"]) == 4)


if __name__ == "__main__":
    unittest.main()
