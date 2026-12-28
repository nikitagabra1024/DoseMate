import sys
import unittest
from pathlib import Path

from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from database import Base, SessionLocal, engine
import models  # noqa: F401


EXPECTED_TABLES = {
    "users",
    "patient_profiles",
    "caregiver_connections",
    "consent_records",
    "admin_audit_logs",
    "medical_reports",
    "report_extractions",
    "report_test_results",
    "extracted_medicines",
    "report_explanations",
    "medicines",
    "medicine_schedules",
    "reminders",
    "reminder_events",
    "push_subscriptions",
}


class DatabaseVerificationTests(unittest.TestCase):
    def test_all_expected_tables_exist(self):
        inspector = inspect(engine)
        actual_tables = set(inspector.get_table_names())
        self.assertTrue(
            EXPECTED_TABLES.issubset(actual_tables),
            f"Missing tables: {EXPECTED_TABLES - actual_tables}",
        )

    def test_all_sqlalchemy_models_match_db_columns(self):
        inspector = inspect(engine)
        for table_name, table in Base.metadata.tables.items():
            db_cols = {col["name"] for col in inspector.get_columns(table_name)}
            model_cols = {col.name for col in table.columns}
            missing = model_cols - db_cols
            self.assertFalse(
                missing,
                f"Table '{table_name}' missing columns from model: {missing}",
            )

    def test_foreign_key_relationships_exist(self):
        inspector = inspect(engine)
        required_fks = {
            "patient_profiles": {"users"},
            "caregiver_connections": {"users"},
            "medical_reports": {"users"},
            "report_extractions": {"medical_reports"},
            "report_test_results": {"medical_reports", "users"},
            "extracted_medicines": {"medical_reports", "users"},
            "report_explanations": {"medical_reports"},
            "medicines": {"users", "medical_reports", "extracted_medicines"},
            "medicine_schedules": {"medicines"},
            "reminders": {"medicine_schedules"},
            "reminder_events": {"reminders", "users"},
            "admin_audit_logs": {"users"},
        }
        for table_name, expected_targets in required_fks.items():
            actual_targets = {fk["referred_table"] for fk in inspector.get_foreign_keys(table_name)}
            self.assertTrue(
                expected_targets.issubset(actual_targets),
                f"Table '{table_name}' missing FKs to {expected_targets - actual_targets}",
            )

    def test_unique_constraints_and_indexes_exist(self):
        inspector = inspect(engine)

        def unique_cols(table_name):
            uniques = {tuple(u["column_names"]) for u in inspector.get_unique_constraints(table_name)}
            indexes = {
                tuple(i["column_names"])
                for i in inspector.get_indexes(table_name)
                if i.get("unique")
            }
            return uniques | indexes

        self.assertIn(("email",), unique_cols("users"))
        self.assertIn(("phone",), unique_cols("users"))
        self.assertIn(("user_id",), unique_cols("patient_profiles"))
        self.assertIn(("patient_id", "caregiver_id"), unique_cols("caregiver_connections"))
        self.assertIn(("report_id",), unique_cols("report_extractions"))
        self.assertIn(("source_extracted_medicine_id",), unique_cols("medicines"))
        self.assertIn(("schedule_id", "due_at"), unique_cols("reminders"))

    def test_foreign_key_constraint_enforced_with_rollback(self):
        db = SessionLocal()
        try:
            with self.assertRaises(IntegrityError):
                db.execute(
                    text(
                        "INSERT INTO medical_reports "
                        "(patient_id, uploaded_by, file_name, file_path, file_type, report_type, processing_status) "
                        "VALUES (999999, 999999, 'bad.pdf', 'uploads/bad.pdf', 'PDF', 'LAB_REPORT', 'UPLOADED')"
                    )
                )
                db.flush()
        finally:
            db.rollback()
            db.close()

    def test_schema_sql_file_contains_all_tables(self):
        schema_path = BACKEND_DIR.parent / "database" / "schema.sql"
        self.assertTrue(schema_path.is_file(), "database/schema.sql missing")
        content = schema_path.read_text(encoding="utf-8")
        for table in EXPECTED_TABLES:
            self.assertIn(f"CREATE TABLE IF NOT EXISTS `{table}`", content)

    def test_core_queries_execute_cleanly(self):
        db = SessionLocal()
        try:
            self.assertEqual(db.execute(text("SELECT 1")).scalar(), 1)
            for table in EXPECTED_TABLES:
                count = db.execute(text(f"SELECT COUNT(*) FROM `{table}`")).scalar()
                self.assertIsInstance(count, int)
        finally:
            db.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
