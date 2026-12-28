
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
    dosage: str
    frequency: str
    time_of_day: Literal["MORNING", "AFTERNOON", "NIGHT"]
    scheduled_time: time
    start_date: date
    end_date: date | None = None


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


class ReportExplanationRequest(BaseModel):

    language_code: Literal["EN", "HI", "MR"] = "EN"