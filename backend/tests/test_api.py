import io
import os
import sys
import unittest
import uuid
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ["RATE_LIMIT_ENABLED"] = "false"

import pymupdf
from fastapi.testclient import TestClient

from database import SessionLocal
from main import app
from models import AdminAuditLog, CaregiverConnection, MedicalReport, User
from services.auth_service import password_hash
from utils.middleware import RateLimitMiddleware


def _make_pdf_bytes(text_lines: list[str]) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    y = 72
    for line in text_lines:
        page.insert_text((72, y), line)
        y += 20
    data = doc.tobytes()
    doc.close()
    return data


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


class DoseMateAPITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.tag = uuid.uuid4().hex[:8]
        cls.password = "StrongPass@123"
        cls.created_user_ids: list[int] = []
        cls.created_file_paths: list[str] = []

        # Register patient A, patient B, caregiver
        cls.patient_email = f"pat_a_{cls.tag}@example.com"
        cls.other_patient_email = f"pat_b_{cls.tag}@example.com"
        cls.caregiver_email = f"care_{cls.tag}@example.com"
        cls.admin_email = f"admin_{cls.tag}@example.com"

        r1 = cls.client.post("/auth/register", json={
            "full_name": "Patient Alpha",
            "email": cls.patient_email,
            "phone": f"+9191{int(cls.tag, 16) % 100000000:08d}",
            "password": cls.password,
            "account_type": "PATIENT",
        })
        assert r1.status_code == 200, r1.text
        cls.patient_id = r1.json()["user"]["user_id"]
        cls.created_user_ids.append(cls.patient_id)

        r2 = cls.client.post("/auth/register", json={
            "full_name": "Patient Beta",
            "email": cls.other_patient_email,
            "password": cls.password,
            "account_type": "PATIENT",
        })
        assert r2.status_code == 200, r2.text
        cls.other_patient_id = r2.json()["user"]["user_id"]
        cls.created_user_ids.append(cls.other_patient_id)

        r3 = cls.client.post("/auth/register", json={
            "full_name": "Caregiver Test",
            "email": cls.caregiver_email,
            "password": cls.password,
            "account_type": "CAREGIVER",
        })
        assert r3.status_code == 200, r3.text
        cls.caregiver_id = r3.json()["user"]["user_id"]
        cls.created_user_ids.append(cls.caregiver_id)

        # Create admin directly in DB (self-registration as ADMIN must stay forbidden)
        db = SessionLocal()
        try:
            admin = User(
                full_name="Admin Test",
                email=cls.admin_email,
                password_hash=password_hash.hash(cls.password),
                account_type="ADMIN",
                is_active=True,
            )
            db.add(admin)
            db.commit()
            db.refresh(admin)
            cls.admin_id = admin.user_id
            cls.created_user_ids.append(cls.admin_id)
        finally:
            db.close()

        # Login all 4 accounts
        cls.patient_token = cls.client.post("/auth/login", json={
            "email": cls.patient_email, "password": cls.password
        }).json()["access_token"]
        cls.other_patient_token = cls.client.post("/auth/login", json={
            "email": cls.other_patient_email, "password": cls.password
        }).json()["access_token"]
        cls.caregiver_token = cls.client.post("/auth/login", json={
            "email": cls.caregiver_email, "password": cls.password
        }).json()["access_token"]
        cls.admin_token = cls.client.post("/auth/login", json={
            "email": cls.admin_email, "password": cls.password
        }).json()["access_token"]

    @classmethod
    def tearDownClass(cls):
        db = SessionLocal()
        try:
            # Remove test files
            reports = db.query(MedicalReport).filter(
                MedicalReport.patient_id.in_(cls.created_user_ids)
            ).all()
            for rep in reports:
                if rep.file_path and os.path.isfile(rep.file_path):
                    os.remove(rep.file_path)
            for p in cls.created_file_paths:
                if os.path.isfile(p):
                    os.remove(p)

            # Delete dependent rows created during tests in FK-safe order
            db.query(AdminAuditLog).filter(
                (AdminAuditLog.admin_user_id.in_(cls.created_user_ids))
                | (AdminAuditLog.target_user_id.in_(cls.created_user_ids))
            ).delete(synchronize_session=False)
            db.query(CaregiverConnection).filter(
                (CaregiverConnection.patient_id.in_(cls.created_user_ids))
                | (CaregiverConnection.caregiver_id.in_(cls.created_user_ids))
            ).delete(synchronize_session=False)

            from models import Medicine, ReminderEvent, ReportTestResult, ExtractedMedicine
            meds = db.query(Medicine).filter(Medicine.patient_id.in_(cls.created_user_ids)).all()
            med_ids = [m.medicine_id for m in meds]
            if med_ids:
                db.query(Medicine).filter(Medicine.medicine_id.in_(med_ids)).delete(synchronize_session=False)

            if reports:
                report_ids = [r.report_id for r in reports]
                db.query(ReportTestResult).filter(ReportTestResult.report_id.in_(report_ids)).delete(synchronize_session=False)
                db.query(ExtractedMedicine).filter(ExtractedMedicine.report_id.in_(report_ids)).delete(synchronize_session=False)
                db.query(MedicalReport).filter(MedicalReport.report_id.in_(report_ids)).delete(synchronize_session=False)

            db.query(ReminderEvent).filter(ReminderEvent.action_by.in_(cls.created_user_ids)).delete(synchronize_session=False)
            db.query(User).filter(User.user_id.in_(cls.created_user_ids)).delete(synchronize_session=False)
            db.commit()
        finally:
            db.close()

    # 1. System & security headers
    def test_system_endpoints_and_security_headers(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("X-Request-ID", r.headers)
        self.assertEqual(r.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(r.headers.get("X-Frame-Options"), "DENY")

        health = self.client.get("/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json()["status"], "healthy")

        test_db = self.client.get("/test-db")
        self.assertEqual(test_db.status_code, 200)

    # 2. Authentication lifecycle & edge cases
    def test_auth_register_login_me_logout(self):
        # Cannot self-register as ADMIN
        bad_role = self.client.post("/auth/register", json={
            "full_name": "Fake Admin",
            "email": f"fakeadmin_{self.tag}@example.com",
            "password": self.password,
            "account_type": "ADMIN",
        })
        self.assertEqual(bad_role.status_code, 422)

        # Duplicate email returns 409
        dup = self.client.post("/auth/register", json={
            "full_name": "Dup User",
            "email": self.patient_email.upper(),
            "password": self.password,
            "account_type": "PATIENT",
        })
        self.assertEqual(dup.status_code, 409)

        # Invalid password returns 401
        bad_login = self.client.post("/auth/login", json={
            "email": self.patient_email,
            "password": "WrongPassword!",
        })
        self.assertEqual(bad_login.status_code, 401)

        # Missing token returns 401
        no_tok = self.client.get("/auth/me")
        self.assertEqual(no_tok.status_code, 401)

        # Valid token on fresh session -> /me -> logout -> revoked 401
        login = self.client.post("/auth/login", json={
            "email": self.patient_email,
            "password": self.password,
        })
        self.assertEqual(login.status_code, 200)
        temp_token = login.json()["access_token"]
        me = self.client.get("/auth/me", headers=_auth_header(temp_token))
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()["user"]["user_id"], self.patient_id)

        out = self.client.post("/auth/logout", headers=_auth_header(temp_token))
        self.assertEqual(out.status_code, 200)
        after = self.client.get("/auth/me", headers=_auth_header(temp_token))
        self.assertEqual(after.status_code, 401)

    # 3. Authorization + caregiver connection workflow + admin audit
    def test_authorization_and_caregiver_and_admin(self):
        # Other patient blocked from reading patient A's reports
        r_block = self.client.get(
            f"/reports?patient_id={self.patient_id}",
            headers=_auth_header(self.other_patient_token),
        )
        self.assertEqual(r_block.status_code, 403)

        # Unapproved caregiver blocked
        r_cg_block = self.client.get(
            f"/reports?patient_id={self.patient_id}",
            headers=_auth_header(self.caregiver_token),
        )
        self.assertEqual(r_cg_block.status_code, 403)

        # Create pending caregiver connection
        conn_res = self.client.post(
            "/caregivers/connections",
            json={"patient_id": self.patient_id, "caregiver_id": self.caregiver_id},
            headers=_auth_header(self.patient_token),
        )
        self.assertEqual(conn_res.status_code, 201)
        conn_id = conn_res.json()["connection"]["connection_id"]

        # Caregiver cannot approve their own connection
        cg_self_approve = self.client.put(
            f"/caregivers/connections/{conn_id}/status",
            json={"status": "APPROVED"},
            headers=_auth_header(self.caregiver_token),
        )
        self.assertEqual(cg_self_approve.status_code, 403)

        # Patient approves -> caregiver gains access
        pat_approve = self.client.put(
            f"/caregivers/connections/{conn_id}/status",
            json={"status": "APPROVED"},
            headers=_auth_header(self.patient_token),
        )
        self.assertEqual(pat_approve.status_code, 200)
        r_cg_ok = self.client.get(
            f"/reports?patient_id={self.patient_id}",
            headers=_auth_header(self.caregiver_token),
        )
        self.assertEqual(r_cg_ok.status_code, 200)

        # Non-admin blocked from /admin/*
        self.assertEqual(
            self.client.get("/admin/users", headers=_auth_header(self.patient_token)).status_code,
            403,
        )
        # Admin can list users, deactivate & reactivate other patient, and view audit logs
        users_res = self.client.get("/admin/users", headers=_auth_header(self.admin_token))
        self.assertEqual(users_res.status_code, 200)

        deact = self.client.put(
            f"/admin/users/{self.other_patient_id}/status",
            json={"is_active": False},
            headers=_auth_header(self.admin_token),
        )
        self.assertEqual(deact.status_code, 200)
        inactive_login = self.client.post("/auth/login", json={
            "email": self.other_patient_email,
            "password": self.password,
        })
        self.assertEqual(inactive_login.status_code, 403)

        react = self.client.put(
            f"/admin/users/{self.other_patient_id}/status",
            json={"is_active": True},
            headers=_auth_header(self.admin_token),
        )
        self.assertEqual(react.status_code, 200)

        logs_res = self.client.get("/admin/audit-logs", headers=_auth_header(self.admin_token))
        self.assertEqual(logs_res.status_code, 200)
        self.assertGreaterEqual(logs_res.json()["total_logs"], 2)

    # 4. Upload validation edge cases
    def test_report_upload_validation(self):
        headers = _auth_header(self.patient_token)

        # Bad extension
        r_ext = self.client.post(
            "/reports/upload",
            data={"patient_id": self.patient_id, "uploaded_by": self.patient_id, "report_type": "LAB_REPORT"},
            files={"file": ("malware.exe", b"MZ1234", "application/octet-stream")},
            headers=headers,
        )
        self.assertEqual(r_ext.status_code, 415)

        # Spoofed PDF magic bytes
        r_spoof = self.client.post(
            "/reports/upload",
            data={"patient_id": self.patient_id, "uploaded_by": self.patient_id, "report_type": "LAB_REPORT"},
            files={"file": ("fake.pdf", b"not a real pdf file", "application/pdf")},
            headers=headers,
        )
        self.assertEqual(r_spoof.status_code, 415)

        # Empty file
        r_empty = self.client.post(
            "/reports/upload",
            data={"patient_id": self.patient_id, "uploaded_by": self.patient_id, "report_type": "LAB_REPORT"},
            files={"file": ("empty.pdf", b"", "application/pdf")},
            headers=headers,
        )
        self.assertEqual(r_empty.status_code, 400)

        # Invalid report type
        r_type = self.client.post(
            "/reports/upload",
            data={"patient_id": self.patient_id, "uploaded_by": self.patient_id, "report_type": "INVALID"},
            files={"file": ("ok.pdf", _make_pdf_bytes(["hello"]), "application/pdf")},
            headers=headers,
        )
        self.assertEqual(r_type.status_code, 400)

        # Oversized file (mock MAX_FILE_SIZE small so test is fast)
        with patch("services.report_service.MAX_FILE_SIZE", 50):
            r_big = self.client.post(
                "/reports/upload",
                data={"patient_id": self.patient_id, "uploaded_by": self.patient_id, "report_type": "LAB_REPORT"},
                files={"file": ("big.pdf", b"%PDF-" + b"x" * 200, "application/pdf")},
                headers=headers,
            )
            self.assertEqual(r_big.status_code, 413)

        # Impersonation rejected
        r_imp = self.client.post(
            "/reports/upload",
            data={"patient_id": self.patient_id, "uploaded_by": self.other_patient_id, "report_type": "LAB_REPORT"},
            files={"file": ("ok.pdf", _make_pdf_bytes(["hello"]), "application/pdf")},
            headers=headers,
        )
        self.assertEqual(r_imp.status_code, 403)

    # 5. End-to-end: Upload -> OCR -> Extract -> Verify -> Explain -> Trends -> Medicine -> Schedule -> Reminders
    def test_full_medical_pipeline_and_edge_cases(self):
        headers = _auth_header(self.patient_token)
        test_name = f"HemoglobinTest{self.tag}"

        # Report 1 (earlier date)
        pdf1 = _make_pdf_bytes([
            f"{test_name} 11.5 g/dL 12.0-16.0",
            "Glucose 95 mg/dL 70-100",
            "1. Metformin 500 mg twice daily after meals",
        ])
        up1 = self.client.post(
            "/reports/upload",
            data={
                "patient_id": self.patient_id,
                "uploaded_by": self.patient_id,
                "report_type": "LAB_REPORT",
                "report_date": "2026-10-01",
            },
            files={"file": ("lab1.pdf", pdf1, "application/pdf")},
            headers=headers,
        )
        self.assertEqual(up1.status_code, 200, up1.text)
        rep1_id = up1.json()["report_id"]

        # Protected file download works for owner, blocked for other patient
        dl_ok = self.client.get(f"/reports/{rep1_id}/file", headers=headers)
        self.assertEqual(dl_ok.status_code, 200)
        self.assertTrue(dl_ok.content.startswith(b"%PDF-"))
        dl_bad = self.client.get(
            f"/reports/{rep1_id}/file",
            headers=_auth_header(self.other_patient_token),
        )
        self.assertEqual(dl_bad.status_code, 403)

        # OCR process + re-process upsert (must not crash with 500)
        proc1 = self.client.post(f"/reports/{rep1_id}/process", headers=headers)
        self.assertEqual(proc1.status_code, 200, proc1.text)
        self.assertIn(test_name, proc1.json()["extracted_text"])

        proc1_again = self.client.post(f"/reports/{rep1_id}/process", headers=headers)
        self.assertEqual(proc1_again.status_code, 200, proc1_again.text)

        # Extract test results + deduplication on re-run
        ext_t1 = self.client.post(f"/reports/{rep1_id}/extract-test-results", headers=headers)
        self.assertEqual(ext_t1.status_code, 200)
        self.assertEqual(ext_t1.json()["total_results"], 2)
        ext_t1_dup = self.client.post(f"/reports/{rep1_id}/extract-test-results", headers=headers)
        self.assertEqual(ext_t1_dup.json()["total_results"], 0)

        # Extract medicines: must capture Metformin, MUST NOT capture "Glucose 95 mg/dL"!
        ext_m1 = self.client.post(f"/reports/{rep1_id}/extract-medicines", headers=headers)
        self.assertEqual(ext_m1.status_code, 200)
        self.assertEqual(ext_m1.json()["total_medicines"], 1)
        meds_list = self.client.get(f"/reports/{rep1_id}/extracted-medicines", headers=headers).json()["medicines"]
        self.assertEqual(meds_list[0]["medicine_name"], "Metformin")
        ext_med_id = meds_list[0]["extracted_medicine_id"]

        # Unconfirmed test results cannot generate Gemini explanation (400)
        exp_unconf = self.client.post(
            f"/reports/{rep1_id}/explanation",
            json={"language_code": "EN"},
            headers=headers,
        )
        self.assertEqual(exp_unconf.status_code, 400)

        # Verify test results & extracted medicine -> report becomes VERIFIED
        t_results = self.client.get(f"/reports/{rep1_id}/test-results", headers=headers).json()["test_results"]
        for tr in t_results:
            vr = self.client.put(
                f"/reports/test-results/{tr['result_id']}/verify",
                json={"verified_by": self.patient_id, "verification_status": "CONFIRMED"},
                headers=headers,
            )
            self.assertEqual(vr.status_code, 200)

        vm = self.client.put(
            f"/reports/extracted-medicines/{ext_med_id}/verify",
            json={"confirmed_by": self.patient_id, "verification_status": "CONFIRMED"},
            headers=headers,
        )
        self.assertEqual(vm.status_code, 200)

        rep1_meta = self.client.get(f"/reports/{rep1_id}", headers=headers).json()["report"]
        self.assertEqual(rep1_meta["processing_status"], "VERIFIED")

        # Promote extracted medicine -> duplicate returns 409
        prom = self.client.post(f"/medicines/from-extracted/{ext_med_id}", headers=headers)
        self.assertEqual(prom.status_code, 200)
        prom_dup = self.client.post(f"/medicines/from-extracted/{ext_med_id}", headers=headers)
        self.assertEqual(prom_dup.status_code, 409)

        # Gemini explanation mocked for HI language + fenced JSON handling
        fake_response = SimpleNamespace(
            text='```json\n{"summary":"सरल सारांश","explanation":"विस्तृत जानकारी","safety_note":"डॉक्टर से सलाह लें"}\n```'
        )
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key-for-mock"}, clear=False), \
             patch("services.explanation_service.genai.Client") as mock_client:
            mock_client.return_value.models.generate_content.return_value = fake_response
            exp_hi = self.client.post(
                f"/reports/{rep1_id}/explanation",
                json={"language_code": "HI"},
                headers=headers,
            )
            self.assertEqual(exp_hi.status_code, 200, exp_hi.text)
            self.assertEqual(exp_hi.json()["language_code"], "HI")

        exps = self.client.get(f"/reports/{rep1_id}/explanations?language_code=HI", headers=headers)
        self.assertEqual(exps.status_code, 200)
        self.assertEqual(exps.json()["total_explanations"], 1)

        # Missing GEMINI_API_KEY returns 503
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}, clear=False):
            exp_nokey = self.client.post(
                f"/reports/{rep1_id}/explanation",
                json={"language_code": "EN"},
                headers=headers,
            )
            self.assertEqual(exp_nokey.status_code, 503)

        # Report 2 (later date) + Report 3 (missing date) for health trends & missing data
        pdf2 = _make_pdf_bytes([f"{test_name} 13.0 g/dL 12.0-16.0"])
        up2 = self.client.post(
            "/reports/upload",
            data={
                "patient_id": self.patient_id,
                "uploaded_by": self.patient_id,
                "report_type": "LAB_REPORT",
                "report_date": "2026-11-01",
            },
            files={"file": ("lab2.pdf", pdf2, "application/pdf")},
            headers=headers,
        )
        rep2_id = up2.json()["report_id"]
        self.client.post(f"/reports/{rep2_id}/process", headers=headers)
        self.client.post(f"/reports/{rep2_id}/extract-test-results", headers=headers)
        tr2 = self.client.get(f"/reports/{rep2_id}/test-results", headers=headers).json()["test_results"][0]
        self.client.put(
            f"/reports/test-results/{tr2['result_id']}/verify",
            json={"verified_by": self.patient_id, "verification_status": "CONFIRMED"},
            headers=headers,
        )

        # Report 3 without report_date -> counted in missing_data.missing_date_count
        pdf3 = _make_pdf_bytes([f"{test_name} 14.0 g/dL 12.0-16.0"])
        up3 = self.client.post(
            "/reports/upload",
            data={"patient_id": self.patient_id, "uploaded_by": self.patient_id, "report_type": "LAB_REPORT"},
            files={"file": ("lab3.pdf", pdf3, "application/pdf")},
            headers=headers,
        )
        rep3_id = up3.json()["report_id"]
        self.client.post(f"/reports/{rep3_id}/process", headers=headers)
        self.client.post(f"/reports/{rep3_id}/extract-test-results", headers=headers)
        tr3 = self.client.get(f"/reports/{rep3_id}/test-results", headers=headers).json()["test_results"][0]
        self.client.put(
            f"/reports/test-results/{tr3['result_id']}/verify",
            json={"verified_by": self.patient_id, "verification_status": "CONFIRMED"},
            headers=headers,
        )

        trend_tests = self.client.get(f"/health-trends/tests?patient_id={self.patient_id}", headers=headers)
        self.assertIn(test_name, trend_tests.json()["tests"])

        trend = self.client.get(
            f"/health-trends?patient_id={self.patient_id}&test_name={test_name}",
            headers=headers,
        ).json()
        self.assertEqual(trend["total_records"], 2)
        self.assertEqual(trend["comparison"]["trend_direction"], "INCREASED")
        self.assertEqual(trend["comparison"]["change"], 1.5)
        self.assertEqual(trend["comparison"]["latest_reference_status"], "NORMAL")
        self.assertEqual(trend["missing_data"]["missing_date_count"], 1)

        # Medicine CRUD + Schedule + Reminders
        med_create = self.client.post(
            "/medicines",
            json={
                "patient_id": self.patient_id,
                "medicine_name": "Vitamin D3",
                "medicine_form": "Capsule",
                "instructions": "After breakfast",
            },
            headers=headers,
        )
        self.assertEqual(med_create.status_code, 201)
        med_id = med_create.json()["medicine"]["medicine_id"]

        med_upd = self.client.put(
            f"/medicines/{med_id}",
            json={"instructions": "With milk"},
            headers=headers,
        )
        self.assertEqual(med_upd.status_code, 200)
        self.assertEqual(med_upd.json()["medicine"]["instructions"], "With milk")

        today = date.today()
        sched = self.client.post(
            f"/medicines/{med_id}/schedules",
            json={
                "medicine_id": med_id,
                "dosage": "1 capsule",
                "frequency": "Once daily",
                "time_of_day": "MORNING",
                "scheduled_time": "08:00:00",
                "start_date": str(today),
                "end_date": str(today + timedelta(days=2)),
            },
            headers=headers,
        )
        self.assertEqual(sched.status_code, 200)
        sched_id = sched.json()["schedule_id"]

        # Update schedule
        sched_upd = self.client.put(
            f"/schedules/{sched_id}",
            json={"dosage": "2 capsules"},
            headers=headers,
        )
        self.assertEqual(sched_upd.status_code, 200)

        # Generate reminders (idempotent)
        gen1 = self.client.post(
            f"/schedules/{sched_id}/generate-reminders?start_date={today}&end_date={today + timedelta(days=2)}",
            headers=headers,
        )
        self.assertEqual(gen1.status_code, 200)
        self.assertEqual(gen1.json()["reminders_created"], 3)
        gen2 = self.client.post(
            f"/schedules/{sched_id}/generate-reminders?start_date={today}&end_date={today + timedelta(days=2)}",
            headers=headers,
        )
        self.assertEqual(gen2.json()["reminders_created"], 0)

        # Today's reminders & status update + double-complete 409
        today_res = self.client.get(f"/reminders/today?patient_id={self.patient_id}", headers=headers)
        self.assertEqual(today_res.status_code, 200)
        self.assertGreaterEqual(today_res.json()["total_reminders"], 1)
        rem_id = today_res.json()["reminders"][0]["reminder_id"]

        taken = self.client.put(
            f"/reminders/{rem_id}/status",
            json={"action": "TAKEN", "action_by": self.patient_id, "notes": "Taken on time"},
            headers=headers,
        )
        self.assertEqual(taken.status_code, 200)

        taken_again = self.client.put(
            f"/reminders/{rem_id}/status",
            json={"action": "SKIPPED", "action_by": self.patient_id},
            headers=headers,
        )
        self.assertEqual(taken_again.status_code, 409)

        hist = self.client.get(f"/reminders/history?patient_id={self.patient_id}&action=TAKEN", headers=headers)
        self.assertEqual(hist.status_code, 200)
        self.assertGreaterEqual(hist.json()["total_records"], 1)

        # Delete medicine (cascades schedule & reminders)
        del_med = self.client.delete(f"/medicines/{med_id}", headers=headers)
        self.assertEqual(del_med.status_code, 200)
        self.assertEqual(self.client.get(f"/medicines/{med_id}", headers=headers).status_code, 404)

    # 6. Rate limiting test
    def test_rate_limiter_returns_429(self):
        with patch.dict(
            os.environ,
            {
                "RATE_LIMIT_ENABLED": "true",
                "RATE_LIMIT_REQUESTS": "2",
                "RATE_LIMIT_WINDOW_SECONDS": "60",
            },
            clear=False,
        ):
            # Reset middleware bucket state if present
            node = app.middleware_stack
            while node is not None:
                if isinstance(node, RateLimitMiddleware):
                    node.reset()
                    break
                node = getattr(node, "app", None)

            r1 = self.client.get("/test-db")
            r2 = self.client.get("/test-db")
            r3 = self.client.get("/test-db")
            self.assertEqual(r1.status_code, 200)
            self.assertEqual(r2.status_code, 200)
            self.assertEqual(r3.status_code, 429)
            self.assertIn("Retry-After", r3.headers)


if __name__ == "__main__":
    unittest.main(verbosity=2)
