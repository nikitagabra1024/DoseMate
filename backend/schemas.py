from pydantic import BaseModel, EmailStr, Field
from typing import Literal
from datetime import date, time


class UserRegister(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=20)
    password: str = Field(min_length=8, max_length=128)
    account_type: Literal["PATIENT", "CAREGIVER"] = "PATIENT"
    preferred_language: Literal["ENGLISH", "HINDI", "MARATHI"] = "ENGLISH"


class CaregiverInviteCreate(BaseModel):
    patient_id: int
    caregiver_email: EmailStr
    invited_by: int


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ReportUploadResponse(BaseModel):
    report_id: int
    patient_id: int
    uploaded_by: int
    file_name: str
    file_type: str
    report_type: str
    processing_status: str
    message: str


class TestResultVerification(BaseModel):
    verified_by: int
    test_name: str | None = None
    test_value: str | None = None
    numeric_value: float | None = None
    unit: str | None = None
    reference_range: str | None = None
    verification_status: Literal["CONFIRMED", "NEEDS_REVIEW"] = "CONFIRMED"


class ExtractedMedicineVerification(BaseModel):
    confirmed_by: int
    medicine_name: str | None = None
    dosage: str | None = None
    frequency: str | None = None
    instructions: str | None = None
    verification_status: Literal["CONFIRMED", "NEEDS_REVIEW", "REJECTED"] = "CONFIRMED"


class MedicineScheduleCreate(BaseModel):
    medicine_id: int
    dosage: str
    frequency: str
    time_of_day: Literal["MORNING", "AFTERNOON", "NIGHT"]
    scheduled_time: time
    start_date: date
    end_date: date | None = None


class MedicineManualCreate(BaseModel):
    patient_id: int
    medicine_name: str = Field(min_length=1, max_length=150)
    medicine_form: str | None = "Tablet"
    instructions: str | None = None
    confirmed_by: int
    # Optional initial schedule
    dosage: str | None = None
    frequency: str | None = "Once daily"
    time_of_day: Literal["MORNING", "AFTERNOON", "NIGHT"] | None = None
    scheduled_time: time | None = None
    start_date: date | None = None
    end_date: date | None = None
    generate_days: int = Field(default=0, ge=0, le=30)


class MedicineUpdate(BaseModel):
    medicine_name: str | None = None
    medicine_form: str | None = None
    instructions: str | None = None
    status: Literal["ACTIVE", "PAUSED", "COMPLETED", "STOPPED"] | None = None


class ReminderStatusUpdate(BaseModel):
    status: Literal["PENDING", "TAKEN", "SNOOZED", "SKIPPED", "MISSED"]
    action_by: int
    snooze_minutes: int = Field(default=15, ge=1, le=240)
    notes: str | None = None


class PatientProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=100)
    phone: str | None = Field(default=None, max_length=20)
    date_of_birth: date | None = None
    gender: str | None = None
    preferred_language: Literal["ENGLISH", "HINDI", "MARATHI"] | None = None
    address: str | None = None
    emergency_contact_name: str | None = None
    emergency_contact_phone: str | None = None
    timezone: str | None = "Asia/Kolkata"


class ConsentUpdate(BaseModel):
    status: Literal["GRANTED", "DECLINED", "WITHDRAWN"]


class NotificationPrefToggle(BaseModel):
    user_id: int
    channel: Literal["EMAIL", "SMS"]
    enabled: bool


class AdminUserStatusUpdate(BaseModel):
    is_active: bool
    admin_user_id: int


class AdminUserRoleUpdate(BaseModel):
    account_type: Literal["ADMIN", "PATIENT", "CAREGIVER"]
    admin_user_id: int


class CaregiverConnectionUpdate(BaseModel):
    status: Literal["PENDING", "APPROVED", "REJECTED", "REVOKED"]


class ReminderNotifyRequest(BaseModel):
    channel: Literal["EMAIL", "SMS", "WHATSAPP"] = "WHATSAPP"
    phone: str | None = Field(default=None, max_length=25)
    lang: str = "EN"
