from sqlalchemy import Numeric, Text
from sqlalchemy import ForeignKey, Date, Text
from sqlalchemy import UniqueConstraint, Index
from sqlalchemy import JSON
from sqlalchemy import (
    Column,
    Integer,
    String,
    Boolean,
    DateTime,
    Enum,
    Time,
    func
)

from database import Base


# 1. Users Table
class User(Base):

    __tablename__ = "users"

    user_id = Column(Integer, primary_key=True, autoincrement=True)

    full_name = Column(String(100), nullable=False)

    email = Column(String(150), unique=True, nullable=False)

    phone = Column(String(20), unique=True, nullable=True)

    password_hash = Column(String(255), nullable=False)

    account_type = Column(
        Enum("ADMIN", "PATIENT", "CAREGIVER"),
        nullable=False,
        default="PATIENT"
    )

    is_active = Column(Boolean, default=True)

    created_at = Column(
        DateTime,
        server_default=func.current_timestamp()
    )

    updated_at = Column(
        DateTime,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp()
    )


# 2. Patient Profiles Table
class PatientProfile(Base):

    __tablename__ = "patient_profiles"

    profile_id = Column(Integer, primary_key=True, autoincrement=True)

    user_id = Column(
        Integer,
        ForeignKey("users.user_id"),
        unique=True,
        nullable=False
    )

    date_of_birth = Column(Date)

    gender = Column(String(30))

    preferred_language = Column(
        Enum("ENGLISH", "HINDI", "MARATHI"),
        default="ENGLISH"
    )

    address = Column(Text)

    emergency_contact_name = Column(String(100))

    emergency_contact_phone = Column(String(20))

    timezone = Column(String(64), default="Asia/Kolkata")


# 3. Caregiver Connections Table
class CaregiverConnection(Base):

    __tablename__ = "caregiver_connections"

    connection_id = Column(Integer, primary_key=True, autoincrement=True)

    patient_id = Column(
        Integer,
        ForeignKey("users.user_id"),
        nullable=False
    )

    caregiver_id = Column(
        Integer,
        ForeignKey("users.user_id"),
        nullable=False
    )

    invited_by = Column(
        Integer,
        ForeignKey("users.user_id"),
        nullable=False
    )

    status = Column(
        Enum("PENDING", "APPROVED", "REJECTED", "REVOKED"),
        default="PENDING"
    )

    created_at = Column(
        DateTime,
        server_default=func.current_timestamp()
    )

    approved_at = Column(DateTime, nullable=True)


# 4. Consent Records Table
class ConsentRecord(Base):

    __tablename__ = "consent_records"

    consent_id = Column(Integer, primary_key=True, autoincrement=True)

    user_id = Column(
        Integer,
        ForeignKey("users.user_id"),
        nullable=False
    )

    grantee_user_id = Column(
        Integer,
        ForeignKey("users.user_id"),
        nullable=True
    )

    consent_type = Column(
        Enum(
            "PHONE_USAGE",
            "REMINDER_CHANNEL",
            "CAREGIVER_NOTIFICATIONS",
            "CAREGIVER_ACCESS"
        ),
        nullable=False
    )

    channel = Column(
        Enum("IN_APP", "WEB_PUSH", "SMS", "EMAIL", "NONE"),
        nullable=True
    )

    status = Column(
        Enum("GRANTED", "DECLINED", "WITHDRAWN"),
        nullable=False
    )

    notice_version = Column(String(30))

    granted_at = Column(DateTime, nullable=True)

    withdrawn_at = Column(DateTime, nullable=True)

    created_at = Column(
        DateTime,
        server_default=func.current_timestamp()
    )


# 5. Admin Audit Logs Table
class AdminAuditLog(Base):

    __tablename__ = "admin_audit_logs"

    log_id = Column(Integer, primary_key=True, autoincrement=True)

    admin_user_id = Column(
        Integer,
        ForeignKey("users.user_id"),
        nullable=False
    )

    action = Column(String(100), nullable=False)

    entity_type = Column(String(50))

    entity_id = Column(Integer)

    target_user_id = Column(
        Integer,
        ForeignKey("users.user_id"),
        nullable=True
    )

    details = Column(JSON)

    created_at = Column(
        DateTime,
        server_default=func.current_timestamp()
    )


# 6. Medical Reports Table
class MedicalReport(Base):

    __tablename__ = "medical_reports"

    report_id = Column(Integer, primary_key=True, autoincrement=True)

    patient_id = Column(
        Integer,
        ForeignKey("users.user_id"),
        nullable=False
    )

    uploaded_by = Column(
        Integer,
        ForeignKey("users.user_id"),
        nullable=False
    )

    file_name = Column(String(255), nullable=False)

    file_path = Column(String(500), nullable=False)

    file_type = Column(
        Enum("PDF", "JPG", "JPEG", "PNG"),
        nullable=False
    )

    report_date = Column(Date)

    report_type = Column(
        Enum("LAB_REPORT", "PRESCRIPTION", "OTHER"),
        default="OTHER"
    )

    processing_status = Column(
        Enum(
            "UPLOADED",
            "PROCESSING",
            "NEEDS_REVIEW",
            "VERIFIED",
            "FAILED"
        ),
        default="UPLOADED"
    )

    uploaded_at = Column(
        DateTime,
        server_default=func.current_timestamp()
    )



# 7. Report Extractions Table
class ReportExtraction(Base):

    __tablename__ = "report_extractions"

    extraction_id = Column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    report_id = Column(
        Integer,
        ForeignKey("medical_reports.report_id"),
        unique=True,
        nullable=False
    )

    extracted_text = Column(Text)

    extraction_engine = Column(String(100))

    confidence_score = Column(Numeric(5, 2))

    extraction_status = Column(
        Enum("PENDING", "COMPLETED", "NEEDS_REVIEW", "FAILED"),
        default="PENDING"
    )

    extracted_at = Column(
        DateTime,
        server_default=func.current_timestamp()
    )



# 8. Report Test Results Table
class ReportTestResult(Base):

    __tablename__ = "report_test_results"

    result_id = Column(Integer, primary_key=True, autoincrement=True)

    report_id = Column(
        Integer,
        ForeignKey("medical_reports.report_id"),
        nullable=False
    )

    test_name = Column(String(150), nullable=False)

    test_value = Column(String(100))

    numeric_value = Column(Numeric(12, 4), nullable=True)

    unit = Column(String(50))

    reference_range = Column(String(100))

    confidence_score = Column(Numeric(5, 2))

    verification_status = Column(
        Enum("PENDING", "CONFIRMED", "NEEDS_REVIEW"),
        default="PENDING"
    )

    verified_by = Column(
        Integer,
        ForeignKey("users.user_id"),
        nullable=True
    )

    verified_at = Column(DateTime, nullable=True)



# 9. Extracted Medicines Table
class ExtractedMedicine(Base):

    __tablename__ = "extracted_medicines"

    extracted_medicine_id = Column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    report_id = Column(
        Integer,
        ForeignKey("medical_reports.report_id"),
        nullable=False
    )

    medicine_name = Column(String(150))

    dosage = Column(String(100))

    frequency = Column(String(100))

    instructions = Column(Text)

    confidence_score = Column(Numeric(5, 2))

    verification_status = Column(
        Enum("PENDING", "CONFIRMED", "NEEDS_REVIEW", "REJECTED"),
        default="PENDING"
    )

    confirmed_by = Column(
        Integer,
        ForeignKey("users.user_id"),
        nullable=True
    )

    confirmed_at = Column(DateTime, nullable=True)



# 10. Report Explanations Table
class ReportExplanation(Base):

    __tablename__ = "report_explanations"

    explanation_id = Column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    report_id = Column(
        Integer,
        ForeignKey("medical_reports.report_id"),
        nullable=False
    )

    language_code = Column(
        Enum("EN", "HI", "MR"),
        nullable=False
    )

    summary = Column(Text)

    explanation = Column(Text)

    safety_note = Column(Text)

    created_at = Column(
        DateTime,
        server_default=func.current_timestamp()
    )


# 11. Medicines Table
class Medicine(Base):

    __tablename__ = "medicines"

    medicine_id = Column(Integer, primary_key=True, autoincrement=True)

    patient_id = Column(
        Integer,
        ForeignKey("users.user_id"),
        nullable=False
    )

    source_report_id = Column(
        Integer,
        ForeignKey("medical_reports.report_id"),
        nullable=True
    )

    source_extracted_medicine_id = Column(
        Integer,
        ForeignKey("extracted_medicines.extracted_medicine_id"),
        unique=True,
        nullable=True
    )

    medicine_name = Column(String(150), nullable=False)

    medicine_form = Column(String(50))

    instructions = Column(Text)

    status = Column(
        Enum("ACTIVE", "PAUSED", "COMPLETED", "STOPPED"),
        default="ACTIVE"
    )

    confirmed_by = Column(
        Integer,
        ForeignKey("users.user_id"),
        nullable=False
    )

    confirmed_at = Column(
        DateTime,
        server_default=func.current_timestamp()
    )

    created_at = Column(
        DateTime,
        server_default=func.current_timestamp()
    )


# 12. Medicine Schedules Table
class MedicineSchedule(Base):

    __tablename__ = "medicine_schedules"

    schedule_id = Column(Integer, primary_key=True, autoincrement=True)

    medicine_id = Column(
        Integer,
        ForeignKey("medicines.medicine_id"),
        nullable=False
    )

    dosage = Column(String(100), nullable=False)

    frequency = Column(String(100))

    time_of_day = Column(
        Enum("MORNING", "AFTERNOON", "NIGHT"),
        nullable=True
    )

    scheduled_time = Column(Time, nullable=False)

    start_date = Column(Date, nullable=False)

    end_date = Column(Date, nullable=True)

    is_enabled = Column(Boolean, default=True)

    created_at = Column(
        DateTime,
        server_default=func.current_timestamp()
    )


# 13. Reminders Table
class Reminder(Base):

    __tablename__ = "reminders"

    reminder_id = Column(Integer, primary_key=True, autoincrement=True)

    schedule_id = Column(
        Integer,
        ForeignKey("medicine_schedules.schedule_id"),
        nullable=False
    )

    due_at = Column(DateTime, nullable=False)

    status = Column(
        Enum("PENDING", "TAKEN", "SNOOZED", "SKIPPED", "MISSED"),
        default="PENDING"
    )

    snoozed_until = Column(DateTime, nullable=True)

    action_at = Column(DateTime, nullable=True)

    notification_sent_at = Column(DateTime, nullable=True)

    created_at = Column(
        DateTime,
        server_default=func.current_timestamp()
    )

    __table_args__ = (
        UniqueConstraint("schedule_id", "due_at"),
        Index("idx_reminder_due_status", "status", "due_at")
    )

# 14. Reminder Events Table
class ReminderEvent(Base):

    __tablename__ = "reminder_events"

    event_id = Column(Integer, primary_key=True, autoincrement=True)

    reminder_id = Column(
        Integer,
        ForeignKey("reminders.reminder_id"),
        nullable=False
    )

    action = Column(
        Enum("TAKEN", "SNOOZED", "SKIPPED", "MARKED_MISSED"),
        nullable=False
    )

    action_by = Column(
        Integer,
        ForeignKey("users.user_id"),
        nullable=False
    )

    action_at = Column(
        DateTime,
        server_default=func.current_timestamp()
    )

    notes = Column(Text)



# 15. Push Subscriptions Table
class PushSubscription(Base):

    __tablename__ = "push_subscriptions"

    subscription_id = Column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    user_id = Column(
        Integer,
        ForeignKey("users.user_id"),
        nullable=False
    )

    endpoint = Column(Text, nullable=False)

    p256dh_key = Column(String(255), nullable=False)

    auth_key = Column(String(255), nullable=False)

    is_active = Column(Boolean, default=True)

    created_at = Column(
        DateTime,
        server_default=func.current_timestamp()
    )

