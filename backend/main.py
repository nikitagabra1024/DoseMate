
import os
from datetime import date
from fastapi.middleware.cors import CORSMiddleware
from services.explanation_service import generate_report_explanation
from models import (
    ExtractedMedicine,
    MedicalReport,
    Medicine,
    MedicineSchedule,
    Reminder,
    ReportTestResult,
    User,
)
from routes.extra_routes import router as extra_router
from utils.error_handlers import register_exception_handlers
from utils.logging_config import setup_logging
from utils.middleware import RateLimitMiddleware, RequestContextMiddleware
from utils.security import (
    ensure_actor_matches,
    ensure_patient_access,
    get_current_user,
)
from schemas import (
    UserRegister,
    UserLogin,
    TestResultVerification,
    ExtractedMedicineVerification,
    MedicineScheduleCreate,
    ReminderStatusUpdate,
    ReportExplanationRequest
)

from fastapi import (
    FastAPI,
    Depends,
    UploadFile,
    File,
    Form,
    HTTPException
)

from services.health_trend_service import (
    get_available_trend_tests,
    get_health_trend
)

from sqlalchemy.orm import Session
from sqlalchemy import text

from database import get_db

from services.auth_service import (
    register_user,
    login_user
)

from services.report_service import (
    upload_report,
    get_patient_reports
)

from services.report_processing_service import (
    process_medical_report,
    get_extracted_report_data,
    get_report_test_results
)

from services.test_result_service import save_test_results

from services.verification_service import verify_test_result

from services.medicine_extraction_service import (
    save_extracted_medicines,
    get_extracted_medicines
)

from services.medicine_verification_service import (
    verify_extracted_medicine
)

from services.medicine_service import add_confirmed_medicine

from services.medicine_schedule_service import (
    create_medicine_schedule,
    get_medicine_schedules
)

from services.reminder_service import (
    generate_reminders,
    get_todays_reminders,
    update_reminder_status,
    get_reminder_history
)

app = FastAPI(title="DoseMate API")

setup_logging()
register_exception_handlers(app)

_cors_origins = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:5500"
    ).split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(RequestContextMiddleware)

app.include_router(extra_router)


# =====================================================
# HOME
# =====================================================

@app.get("/")
def home():
    return {
        "message": "Welcome to DoseMate API"
    }


# =====================================================
# TEST DATABASE CONNECTION
# =====================================================

@app.get("/test-db")
def test_database(db: Session = Depends(get_db)):

    try:
        db.execute(text("SELECT 1"))

        return {
            "status": "success",
            "message": "FastAPI connected to MySQL successfully!"
        }

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Database connection failed"
        )


# =====================================================
# USER REGISTRATION
# =====================================================

@app.post("/auth/register")
def register(
    user_data: UserRegister,
    db: Session = Depends(get_db)
):

    result = register_user(user_data, db)

    if result["status"] == "error":
        raise HTTPException(
            status_code=409,
            detail=result["message"]
        )

    return result


# =====================================================
# USER LOGIN
# =====================================================

@app.post("/auth/login")
def login(
    user_data: UserLogin,
    db: Session = Depends(get_db)
):

    result = login_user(user_data, db)

    if result["status"] == "error":
        status_code = 403 if result.get("error_code") == "inactive" else 401
        raise HTTPException(
            status_code=status_code,
            detail=result["message"]
        )

    return result


# =====================================================
# UPLOAD MEDICAL REPORT
# =====================================================

@app.post("/reports/upload")
def upload_medical_report(
    file: UploadFile = File(...),
    patient_id: int = Form(...),
    uploaded_by: int = Form(...),
    report_type: str = Form(...),
    report_date: date | None = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    ensure_patient_access(current_user, patient_id, db)
    ensure_actor_matches(current_user, uploaded_by, "uploaded_by")

    if report_type not in ["LAB_REPORT", "PRESCRIPTION", "OTHER"]:
        raise HTTPException(
            status_code=400,
            detail="Invalid report type"
        )

    report = upload_report(
        file=file,
        patient_id=patient_id,
        uploaded_by=uploaded_by,
        report_type=report_type,
        report_date=report_date,
        db=db
    )

    return {
        "report_id": report.report_id,
        "patient_id": report.patient_id,
        "uploaded_by": report.uploaded_by,
        "file_name": report.file_name,
        "file_type": report.file_type,
        "report_date": report.report_date,
        "report_type": report.report_type,
        "processing_status": report.processing_status,
        "message": "Report uploaded successfully"
    }


# =====================================================
# GET ALL REPORTS OF A PATIENT
# =====================================================

@app.get("/reports")
def get_reports(
    patient_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    ensure_patient_access(current_user, patient_id, db)

    reports = get_patient_reports(patient_id, db)

    return {
        "status": "success",
        "total_reports": len(reports),
        "reports": [
            {
                "report_id": report.report_id,
                "patient_id": report.patient_id,
                "uploaded_by": report.uploaded_by,
                "file_name": report.file_name,
                "file_type": report.file_type,
                "report_date": report.report_date,
                "report_type": report.report_type,
                "processing_status": report.processing_status,
                "uploaded_at": report.uploaded_at
            }
            for report in reports
        ]
    }


# =====================================================
# PROCESS MEDICAL REPORT USING OCR
# =====================================================

@app.post("/reports/{report_id}/process")
def process_report(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    report = db.query(MedicalReport).filter(MedicalReport.report_id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Medical report not found")
    ensure_patient_access(current_user, report.patient_id, db)

    result = process_medical_report(report_id, db)

    if result["status"] == "error":
        status_code = 404 if result.get("error_code") == "not_found" else 422
        raise HTTPException(
            status_code=status_code,
            detail=result["message"]
        )

    return result


# =====================================================
# GET EXTRACTED OCR TEXT
# =====================================================

@app.get("/reports/{report_id}/extracted-data")
def get_extracted_data(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    report = db.query(MedicalReport).filter(MedicalReport.report_id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Medical report not found")
    ensure_patient_access(current_user, report.patient_id, db)

    result = get_extracted_report_data(report_id, db)

    if result["status"] == "error":
        raise HTTPException(
            status_code=404,
            detail=result["message"]
        )

    return result


# =====================================================
# GET STRUCTURED TEST RESULTS
# =====================================================

@app.get("/reports/{report_id}/test-results")
def get_test_results(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    report = db.query(MedicalReport).filter(MedicalReport.report_id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Medical report not found")
    ensure_patient_access(current_user, report.patient_id, db)

    results = get_report_test_results(report_id, db)

    return {
        "status": "success",
        "report_id": report_id,
        "total_results": len(results),
        "test_results": results
    }


# =====================================================
# EXTRACT TEST RESULTS FROM OCR TEXT
# =====================================================

@app.post("/reports/{report_id}/extract-test-results")
def extract_test_results(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    report = db.query(MedicalReport).filter(MedicalReport.report_id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Medical report not found")
    ensure_patient_access(current_user, report.patient_id, db)

    result = save_test_results(report_id, db)

    if result["status"] == "error":
        raise HTTPException(
            status_code=404,
            detail=result["message"]
        )

    return result


# =====================================================
# VERIFY TEST RESULTS
# =====================================================

@app.put("/reports/test-results/{result_id}/verify")
def verify_report_test_result(
    result_id: int,
    verification_data: TestResultVerification,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    existing = db.query(ReportTestResult).filter(ReportTestResult.result_id == result_id).first()
    if not existing:
        raise HTTPException(status_code=404, detail="Test result not found")
    report = db.query(MedicalReport).filter(MedicalReport.report_id == existing.report_id).first()
    if report:
        ensure_patient_access(current_user, report.patient_id, db)

    data = verification_data.model_dump(exclude_unset=True)

    verified_by = data.pop("verified_by")
    ensure_actor_matches(current_user, verified_by, "verified_by")

    result = verify_test_result(
        result_id=result_id,
        verified_by=verified_by,
        db=db,
        **data
    )

    if result["status"] == "error":
        status_code = 404 if result.get("error_code") == "not_found" else 400
        raise HTTPException(
            status_code=status_code,
            detail=result["message"]
        )

    return result


# =====================================================
# EXTRACT MEDICINES FROM OCR TEXT
# =====================================================

@app.post("/reports/{report_id}/extract-medicines")
def extract_medicines(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    report = db.query(MedicalReport).filter(MedicalReport.report_id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Medical report not found")
    ensure_patient_access(current_user, report.patient_id, db)

    result = save_extracted_medicines(report_id, db)

    if result["status"] == "error":
        raise HTTPException(
            status_code=404,
            detail=result["message"]
        )

    return result


# =====================================================
# GET EXTRACTED MEDICINES
# =====================================================

@app.get("/reports/{report_id}/extracted-medicines")
def get_report_medicines(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    report = db.query(MedicalReport).filter(MedicalReport.report_id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Medical report not found")
    ensure_patient_access(current_user, report.patient_id, db)

    medicines = get_extracted_medicines(report_id, db)

    return {
        "status": "success",
        "report_id": report_id,
        "total_medicines": len(medicines),
        "medicines": medicines
    }


# =====================================================
# VERIFY EXTRACTED MEDICINE
# =====================================================

@app.put("/reports/extracted-medicines/{extracted_medicine_id}/verify")
def verify_report_medicine(
    extracted_medicine_id: int,
    verification_data: ExtractedMedicineVerification,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    existing = db.query(ExtractedMedicine).filter(
        ExtractedMedicine.extracted_medicine_id == extracted_medicine_id
    ).first()
    if not existing:
        raise HTTPException(status_code=404, detail="Extracted medicine not found")
    report = db.query(MedicalReport).filter(MedicalReport.report_id == existing.report_id).first()
    if report:
        ensure_patient_access(current_user, report.patient_id, db)

    data = verification_data.model_dump(exclude_unset=True)

    confirmed_by = data.pop("confirmed_by")
    ensure_actor_matches(current_user, confirmed_by, "confirmed_by")

    result = verify_extracted_medicine(
        extracted_medicine_id=extracted_medicine_id,
        confirmed_by=confirmed_by,
        db=db,
        **data
    )

    if result["status"] == "error":
        status_code = 404 if result.get("error_code") == "not_found" else 400
        raise HTTPException(
            status_code=status_code,
            detail=result["message"]
        )

    return result


# =====================================================
# ADD CONFIRMED MEDICINE TO MEDICINES TABLE
# =====================================================

@app.post("/medicines/from-extracted/{extracted_medicine_id}")
def add_medicine_from_extraction(
    extracted_medicine_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    existing = db.query(ExtractedMedicine).filter(
        ExtractedMedicine.extracted_medicine_id == extracted_medicine_id
    ).first()
    if not existing:
        raise HTTPException(status_code=404, detail="Extracted medicine not found")
    report = db.query(MedicalReport).filter(MedicalReport.report_id == existing.report_id).first()
    if report:
        ensure_patient_access(current_user, report.patient_id, db)

    result = add_confirmed_medicine(
        extracted_medicine_id=extracted_medicine_id,
        db=db
    )

    if result["status"] == "error":
        code_map = {"not_found": 404, "conflict": 409, "invalid": 400}
        raise HTTPException(
            status_code=code_map.get(result.get("error_code"), 400),
            detail=result["message"]
        )

    return result


# =====================================================
# CREATE MEDICINE SCHEDULE
# =====================================================

@app.post("/medicines/{medicine_id}/schedules")
def create_schedule(
    medicine_id: int,
    schedule_data: MedicineScheduleCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    if medicine_id != schedule_data.medicine_id:
        raise HTTPException(
            status_code=400,
            detail="Medicine ID in URL and request body must match"
        )

    medicine = db.query(Medicine).filter(Medicine.medicine_id == medicine_id).first()
    if not medicine:
        raise HTTPException(status_code=404, detail="Medicine not found")
    ensure_patient_access(current_user, medicine.patient_id, db)

    result = create_medicine_schedule(
        medicine_id=medicine_id,
        dosage=schedule_data.dosage,
        frequency=schedule_data.frequency,
        time_of_day=schedule_data.time_of_day,
        scheduled_time=schedule_data.scheduled_time,
        start_date=schedule_data.start_date,
        end_date=schedule_data.end_date,
        db=db
    )

    if result["status"] == "error":
        raise HTTPException(
            status_code=400,
            detail=result["message"]
        )

    return result


# =====================================================
# GET ALL SCHEDULES OF A MEDICINE
# =====================================================

@app.get("/medicines/{medicine_id}/schedules")
def get_schedules(
    medicine_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    medicine = db.query(Medicine).filter(Medicine.medicine_id == medicine_id).first()
    if not medicine:
        raise HTTPException(status_code=404, detail="Medicine not found")
    ensure_patient_access(current_user, medicine.patient_id, db)

    result = get_medicine_schedules(
        medicine_id=medicine_id,
        db=db
    )

    if isinstance(result, dict) and result.get("status") == "error":
        raise HTTPException(
            status_code=404,
            detail=result["message"]
        )

    return {
        "status": "success",
        "medicine_id": medicine_id,
        "total_schedules": len(result),
        "schedules": result
    }


# =====================================================
# GENERATE REMINDERS FOR A MEDICINE SCHEDULE
# =====================================================

@app.post("/schedules/{schedule_id}/generate-reminders")
def create_reminders(
    schedule_id: int,
    start_date: date,
    end_date: date,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    schedule = db.query(MedicineSchedule).filter(MedicineSchedule.schedule_id == schedule_id).first()
    if not schedule:
        raise HTTPException(status_code=404, detail="Medicine schedule not found")
    medicine = db.query(Medicine).filter(Medicine.medicine_id == schedule.medicine_id).first()
    if medicine:
        ensure_patient_access(current_user, medicine.patient_id, db)

    result = generate_reminders(
        schedule_id=schedule_id,
        start_date=start_date,
        end_date=end_date,
        db=db
    )

    if result["status"] == "error":
        raise HTTPException(
            status_code=400,
            detail=result["message"]
        )

    return result

# =====================================================
# GET TODAY'S MEDICINE REMINDERS
# =====================================================

@app.get("/reminders/today")
def get_today_reminders(
    patient_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    ensure_patient_access(current_user, patient_id, db)

    result = get_todays_reminders(
        patient_id=patient_id,
        db=db
    )

    return result

# =====================================================
# UPDATE REMINDER STATUS
# =====================================================

@app.put("/reminders/{reminder_id}/status")
def update_reminder(
    reminder_id: int,
    reminder_data: ReminderStatusUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    reminder = db.query(Reminder).filter(Reminder.reminder_id == reminder_id).first()
    if not reminder:
        raise HTTPException(status_code=404, detail="Reminder not found")
    schedule = db.query(MedicineSchedule).filter(MedicineSchedule.schedule_id == reminder.schedule_id).first()
    if schedule:
        medicine = db.query(Medicine).filter(Medicine.medicine_id == schedule.medicine_id).first()
        if medicine:
            ensure_patient_access(current_user, medicine.patient_id, db)

    ensure_actor_matches(current_user, reminder_data.action_by, "action_by")

    result = update_reminder_status(
        reminder_id=reminder_id,
        action=reminder_data.action,
        action_by=reminder_data.action_by,
        notes=reminder_data.notes,
        db=db
    )

    if result["status"] == "error":
        code_map = {"not_found": 404, "conflict": 409, "invalid": 400}
        raise HTTPException(
            status_code=code_map.get(result.get("error_code"), 400),
            detail=result["message"]
        )

    return result

# =====================================================
# GET REMINDER HISTORY
# =====================================================

@app.get("/reminders/history")
def get_history(
    patient_id: int,
    limit: int = 100,
    action: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    ensure_patient_access(current_user, patient_id, db)

    result = get_reminder_history(
        patient_id=patient_id,
        limit=limit,
        action_filter=action,
        db=db
    )

    return result

# =====================================================
# GENERATE REPORT EXPLANATION
# =====================================================

@app.post("/reports/{report_id}/explanation")
def create_report_explanation(
    report_id: int,
    request: ReportExplanationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    report = db.query(MedicalReport).filter(MedicalReport.report_id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Medical report not found")
    ensure_patient_access(current_user, report.patient_id, db)

    return generate_report_explanation(
        report_id=report_id,
        language_code=request.language_code,
        db=db
    )
# HEALTH TRENDS APIs


# 1. Get available laboratory tests

@app.get("/health-trends/tests")
def available_trend_tests(
    patient_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    ensure_patient_access(current_user, patient_id, db)

    return get_available_trend_tests(
        patient_id=patient_id,
        db=db
    )


# 2. Get historical values of a selected test

@app.get("/health-trends")
def health_trends(
    patient_id: int,
    test_name: str,
    start_date: date | None = None,
    end_date: date | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    ensure_patient_access(current_user, patient_id, db)

    return get_health_trend(
        patient_id=patient_id,
        test_name=test_name,
        start_date=start_date,
        end_date=end_date,
        db=db
    )

