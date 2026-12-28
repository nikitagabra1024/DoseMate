
from pydantic import BaseModel, EmailStr, Field
from typing import Literal
from datetime import date, time


class UserRegister(BaseModel):

    full_name: str = Field(
        min_length=2,
        max_length=100
    )

    email: EmailStr

    phone: str | None = Field(
        default=None,
        max_length=20
    )

    password: str = Field(
        min_length=8,
        max_length=128
    )

    account_type: Literal["PATIENT", "CAREGIVER"] = "PATIENT"

# Login Schema
class UserLogin(BaseModel):

    email: EmailStr

    password: str = Field(
        min_length=1,
        max_length=128
    )


# Report Upload Response Schema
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

    verification_status: Literal[
        "CONFIRMED",
        "NEEDS_REVIEW",
        "REJECTED"
    ] = "CONFIRMED"


class MedicineScheduleCreate(BaseModel):
    medicine_id: int
    dosage: str = Field(min_length=1, max_length=100)
    frequency: str = Field(min_length=1, max_length=100)
    time_of_day: Literal["MORNING", "AFTERNOON", "NIGHT"]
    scheduled_time: time
    start_date: date
    end_date: date | None = None


class MedicineScheduleUpdate(BaseModel):
    dosage: str | None = Field(default=None, min_length=1, max_length=100)
    frequency: str | None = Field(default=None, min_length=1, max_length=100)
    time_of_day: Literal["MORNING", "AFTERNOON", "NIGHT"] | None = None
    scheduled_time: time | None = None
    start_date: date | None = None
    end_date: date | None = None
    is_enabled: bool | None = None


class MedicineCreate(BaseModel):
    patient_id: int
    medicine_name: str = Field(min_length=1, max_length=150)
    medicine_form: str | None = Field(default=None, max_length=50)
    instructions: str | None = None
    status: Literal["ACTIVE", "PAUSED", "COMPLETED", "STOPPED"] = "ACTIVE"


class MedicineUpdate(BaseModel):
    medicine_name: str | None = Field(default=None, min_length=1, max_length=150)
    medicine_form: str | None = Field(default=None, max_length=50)
    instructions: str | None = None
    status: Literal["ACTIVE", "PAUSED", "COMPLETED", "STOPPED"] | None = None


class ReportUpdate(BaseModel):
    report_date: date | None = None
    report_type: Literal["LAB_REPORT", "PRESCRIPTION", "OTHER"] | None = None


class CaregiverConnectionCreate(BaseModel):
    patient_id: int
    caregiver_id: int


class CaregiverConnectionStatusUpdate(BaseModel):
    status: Literal["APPROVED", "REJECTED", "REVOKED"]


class AdminUserStatusUpdate(BaseModel):
    is_active: bool


class MedicineVerification(BaseModel):
    confirmed_by: int

    medicine_name: str = Field(min_length=1, max_length=150)
    dosage: str | None = None
    frequency: str | None = None
    instructions: str | None = None

    verification_status: Literal[
        "CONFIRMED",
        "NEEDS_REVIEW",
        "REJECTED"
    ] = "CONFIRMED"

class ReminderStatusUpdate(BaseModel):

    action: Literal["TAKEN", "SNOOZED", "SKIPPED"]

    action_by: int

    notes: str | None = Field(default=None, max_length=500)


class ReportExplanationRequest(BaseModel):

    language_code: Literal["EN", "HI", "MR"] = "EN"