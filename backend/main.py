import asyncio
import threading
import re
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

load_dotenv()

from database import SessionLocal, get_db
from models import (
    AdminAuditLog,
    CaregiverConnection,
    ConsentRecord,
    MedicalReport,
    Medicine,
    MedicineSchedule,
    PatientProfile,
    Reminder,
    ReminderEvent,
    ReportTestResult,
    User,
)
from schemas import (
    AdminUserRoleUpdate,
    AdminUserStatusUpdate,
    CaregiverConnectionUpdate,
    CaregiverInviteCreate,
    ConsentUpdate,
    ExtractedMedicineVerification,
    MedicineManualCreate,
    MedicineScheduleCreate,
    MedicineUpdate,
    NotificationPrefToggle,
    PatientProfileUpdate,
    ReminderNotifyRequest,
    ReminderStatusUpdate,
    TestResultVerification,
    UserLogin,
    UserRegister,
)
from services.auth_service import login_user, register_user
from services.explanation_service import get_or_generate_explanation
from services.notification_service import (
    get_provider_status,
    process_due_reminders_once,
    send_reminder_notification,
)
from services.medicine_extraction_service import (
    get_extracted_medicines,
    save_extracted_medicines,
    verify_extracted_medicine,
)
from services.medicine_schedule_service import (
    create_medicine_schedule,
    get_medicine_schedules,
)
from services.medicine_service import add_confirmed_medicine
from services.reminder_service import generate_reminders
from services.report_processing_service import (
    get_extracted_report_data,
    get_report_test_results,
    process_medical_report,
)
from services.report_service import get_patient_reports, upload_report
from services.test_result_service import save_test_results
from services.verification_service import verify_test_result


async def _reminder_scheduler_loop():
    """Runs silently every 30s to send due Email/WhatsApp reminders even when the browser is closed."""
    await asyncio.sleep(5)
    while True:
        try:
            process_due_reminders_once(SessionLocal)
        except Exception as exc:
            print(f"[DoseMate Scheduler] Error: {exc}")
        await asyncio.sleep(30)


@asynccontextmanager
async def lifespan(app: FastAPI):
    from services.ocr_service import warmup_reader
    threading.Thread(target=warmup_reader, daemon=True).start()
    task = asyncio.create_task(_reminder_scheduler_loop())
    try:
        yield
    finally:
        task.cancel()


app = FastAPI(title="DoseMate API", lifespan=lifespan)

# Enable CORS so the HTML/CSS/JS frontend can communicate directly with FastAPI
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =====================================================================
# HEALTH & DATABASE
# =====================================================================

@app.get("/")
def home():
    return {"message": "Welcome to DoseMate API"}


@app.get("/test-db")
def test_database(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {
            "status": "success",
            "message": "FastAPI connected to MySQL successfully!",
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}


# =====================================================================
# AUTHENTICATION
# =====================================================================

@app.post("/auth/register")
def register(user_data: UserRegister, db: Session = Depends(get_db)):
    result = register_user(user_data, db)
    if result["status"] == "error":
        raise HTTPException(status_code=409, detail=result["message"])
    return result


@app.post("/auth/login")
def login(user_data: UserLogin, db: Session = Depends(get_db)):
    result = login_user(user_data, db)
    if result["status"] == "error":
        raise HTTPException(status_code=401, detail=result["message"])
    return result


# =====================================================================
# MEDICAL REPORTS & OCR
# =====================================================================

@app.post("/reports/upload")
def upload_medical_report(
    file: UploadFile = File(...),
    patient_id: int = Form(...),
    uploaded_by: int = Form(...),
    report_type: str = Form(...),
    db: Session = Depends(get_db),
):
    if report_type not in ["LAB_REPORT", "PRESCRIPTION", "OTHER"]:
        raise HTTPException(status_code=400, detail="Invalid report type")

    report = upload_report(
        file=file,
        patient_id=patient_id,
        uploaded_by=uploaded_by,
        report_type=report_type,
        db=db,
    )
    return {
        "report_id": report.report_id,
        "patient_id": report.patient_id,
        "uploaded_by": report.uploaded_by,
        "file_name": report.file_name,
        "file_type": report.file_type,
        "report_type": report.report_type,
        "processing_status": report.processing_status,
        "message": "Report uploaded successfully",
    }


@app.get("/reports")
def get_reports(patient_id: int, db: Session = Depends(get_db)):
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
                "uploaded_at": report.uploaded_at,
            }
            for report in reports
        ],
    }


@app.post("/reports/{report_id}/process")
def process_report(report_id: int, db: Session = Depends(get_db)):
    result = process_medical_report(report_id, db)
    if result["status"] == "error":
        raise HTTPException(status_code=404, detail=result["message"])
    return result


@app.get("/reports/{report_id}/extracted-data")
def get_extracted_data(report_id: int, db: Session = Depends(get_db)):
    result = get_extracted_report_data(report_id, db)
    if result["status"] == "error":
        raise HTTPException(status_code=404, detail=result["message"])
    return result


@app.get("/reports/{report_id}/test-results")
def get_test_results(report_id: int, db: Session = Depends(get_db)):
    results = get_report_test_results(report_id, db)
    return {
        "status": "success",
        "report_id": report_id,
        "total_results": len(results),
        "test_results": results,
    }


@app.post("/reports/{report_id}/extract-test-results")
def extract_test_results(report_id: int, db: Session = Depends(get_db)):
    result = save_test_results(report_id, db)
    if result["status"] == "error":
        raise HTTPException(status_code=404, detail=result["message"])
    return result


@app.put("/reports/test-results/{result_id}/verify")
def verify_report_test_result(
    result_id: int,
    verification_data: TestResultVerification,
    db: Session = Depends(get_db),
):
    data = verification_data.model_dump(exclude_unset=True)
    verified_by = data.pop("verified_by")
    result = verify_test_result(
        result_id=result_id,
        verified_by=verified_by,
        db=db,
        **data,
    )
    if result["status"] == "error":
        raise HTTPException(status_code=404, detail=result["message"])
    return result


@app.post("/reports/{report_id}/extract-medicines")
def extract_medicines(report_id: int, db: Session = Depends(get_db)):
    result = save_extracted_medicines(report_id, db)
    if result["status"] == "error":
        raise HTTPException(status_code=404, detail=result["message"])
    return result


@app.get("/reports/{report_id}/extracted-medicines")
def get_report_medicines(report_id: int, db: Session = Depends(get_db)):
    medicines = get_extracted_medicines(report_id, db)
    return {
        "status": "success",
        "report_id": report_id,
        "total_medicines": len(medicines),
        "medicines": medicines,
    }


@app.get("/extracted-medicines")
def get_patient_extracted_medicines(patient_id: int, db: Session = Depends(get_db)):
    from models import ExtractedMedicine
    rows = (
        db.query(ExtractedMedicine, MedicalReport)
        .join(MedicalReport, ExtractedMedicine.report_id == MedicalReport.report_id)
        .filter(MedicalReport.patient_id == patient_id)
        .order_by(ExtractedMedicine.extracted_medicine_id.desc())
        .all()
    )
    items = []
    seen_pending = set()
    for m, r in rows:
        already_added = db.query(Medicine).filter(
            Medicine.source_extracted_medicine_id == m.extracted_medicine_id
        ).first() is not None

        # Deduplicate repeated uploads of the same medicine + dosage (keep newest row)
        dedupe_key = (
            (m.medicine_name or "").strip().lower(),
            (m.dosage or "").strip().lower(),
        )
        if not already_added and m.verification_status in ("PENDING", "NEEDS_REVIEW"):
            if dedupe_key in seen_pending:
                continue
            seen_pending.add(dedupe_key)

        items.append(
            {
                "extracted_medicine_id": m.extracted_medicine_id,
                "report_id": m.report_id,
                "file_name": r.file_name,
                "report_date": str(r.report_date or r.uploaded_at.date()),
                "medicine_name": m.medicine_name,
                "dosage": m.dosage,
                "frequency": m.frequency,
                "instructions": m.instructions,
                "confidence_score": float(m.confidence_score) if m.confidence_score is not None else None,
                "verification_status": m.verification_status,
                "already_added": already_added,
            }
        )
    return {"status": "success", "total_medicines": len(items), "medicines": items}


@app.put("/reports/extracted-medicines/{extracted_medicine_id}/verify")
def verify_report_medicine(
    extracted_medicine_id: int,
    verification_data: ExtractedMedicineVerification,
    db: Session = Depends(get_db),
):
    data = verification_data.model_dump(exclude_unset=True)
    confirmed_by = data.pop("confirmed_by")
    result = verify_extracted_medicine(
        extracted_medicine_id=extracted_medicine_id,
        confirmed_by=confirmed_by,
        db=db,
        **data,
    )
    if result["status"] == "error":
        raise HTTPException(status_code=404, detail=result["message"])
    return result


# =====================================================================
# REPORT EXPLANATIONS (MULTILINGUAL: EN / HI / MR, GEMINI + SAFE FALLBACK)
# =====================================================================

@app.get("/reports/{report_id}/explanations")
def get_report_explanation(
    report_id: int,
    lang: str = "EN",
    db: Session = Depends(get_db),
):
    result = get_or_generate_explanation(report_id, lang, db, force_regenerate=False)
    if result["status"] == "error":
        raise HTTPException(status_code=404, detail=result["message"])
    return result


@app.post("/reports/{report_id}/explanations")
def regenerate_report_explanation(
    report_id: int,
    lang: str = "EN",
    db: Session = Depends(get_db),
):
    result = get_or_generate_explanation(report_id, lang, db, force_regenerate=True)
    if result["status"] == "error":
        raise HTTPException(status_code=404, detail=result["message"])
    return result


# =====================================================================
# MEDICINES & SCHEDULES
# =====================================================================

@app.post("/medicines/from-extracted/{extracted_medicine_id}")
def add_medicine_from_extraction(
    extracted_medicine_id: int,
    db: Session = Depends(get_db),
):
    result = add_confirmed_medicine(
        extracted_medicine_id=extracted_medicine_id,
        db=db,
    )
    if result["status"] == "error":
        raise HTTPException(status_code=400, detail=result["message"])
    return result


@app.get("/medicines")
def list_medicines(patient_id: int, db: Session = Depends(get_db)):
    meds = (
        db.query(Medicine)
        .filter(Medicine.patient_id == patient_id)
        .order_by(Medicine.created_at.desc())
        .all()
    )
    items = []
    for m in meds:
        schedules = (
            db.query(MedicineSchedule)
            .filter(MedicineSchedule.medicine_id == m.medicine_id)
            .order_by(MedicineSchedule.scheduled_time)
            .all()
        )
        items.append(
            {
                "medicine_id": m.medicine_id,
                "patient_id": m.patient_id,
                "source_report_id": m.source_report_id,
                "source_extracted_medicine_id": m.source_extracted_medicine_id,
                "medicine_name": m.medicine_name,
                "medicine_form": m.medicine_form,
                "instructions": m.instructions,
                "status": m.status,
                "confirmed_by": m.confirmed_by,
                "schedules": [
                    {
                        "schedule_id": s.schedule_id,
                        "medicine_id": s.medicine_id,
                        "dosage": s.dosage,
                        "frequency": s.frequency,
                        "time_of_day": s.time_of_day,
                        "scheduled_time": str(s.scheduled_time),
                        "start_date": str(s.start_date),
                        "end_date": str(s.end_date) if s.end_date else None,
                        "is_enabled": s.is_enabled,
                    }
                    for s in schedules
                ],
            }
        )
    return {"status": "success", "total_medicines": len(items), "medicines": items}


@app.post("/medicines")
def create_manual_medicine(payload: MedicineManualCreate, db: Session = Depends(get_db)):
    try:
        new_med = Medicine(
            patient_id=payload.patient_id,
            medicine_name=payload.medicine_name,
            medicine_form=payload.medicine_form,
            instructions=payload.instructions,
            status="ACTIVE",
            confirmed_by=payload.confirmed_by,
        )
        db.add(new_med)
        db.flush()

        created_schedule = None
        reminders_created = 0
        if payload.dosage and payload.time_of_day and payload.scheduled_time and payload.start_date:
            created_schedule = MedicineSchedule(
                medicine_id=new_med.medicine_id,
                dosage=payload.dosage,
                frequency=payload.frequency or "Once daily",
                time_of_day=payload.time_of_day,
                scheduled_time=payload.scheduled_time,
                start_date=payload.start_date,
                end_date=payload.end_date,
                is_enabled=True,
            )
            db.add(created_schedule)
            db.flush()

            if payload.generate_days > 0:
                if payload.end_date and payload.end_date < payload.start_date:
                    raise HTTPException(
                        status_code=400,
                        detail="End date cannot be before start date",
                    )
                # Generate daily reminders from start_date to end_date when end_date is set;
                # otherwise default to a 7-day reminder list.
                end_gen = (
                    payload.end_date
                    if payload.end_date
                    else payload.start_date + timedelta(days=payload.generate_days - 1)
                )
                cur = payload.start_date
                while cur <= end_gen:
                    due_at = datetime.combine(cur, payload.scheduled_time)
                    db.add(Reminder(schedule_id=created_schedule.schedule_id, due_at=due_at, status="PENDING"))
                    reminders_created += 1
                    cur += timedelta(days=1)

        db.commit()
        db.refresh(new_med)
        return {
            "status": "success",
            "message": "Medicine added successfully",
            "medicine_id": new_med.medicine_id,
            "schedule_id": created_schedule.schedule_id if created_schedule else None,
            "reminders_created": reminders_created,
        }
    except Exception:
        db.rollback()
        raise


@app.put("/medicines/{medicine_id}")
def update_medicine(medicine_id: int, payload: MedicineUpdate, db: Session = Depends(get_db)):
    med = db.query(Medicine).filter(Medicine.medicine_id == medicine_id).first()
    if not med:
        raise HTTPException(status_code=404, detail="Medicine not found")
    if payload.medicine_name is not None:
        med.medicine_name = payload.medicine_name
    if payload.medicine_form is not None:
        med.medicine_form = payload.medicine_form
    if payload.instructions is not None:
        med.instructions = payload.instructions
    if payload.status is not None:
        med.status = payload.status
    db.commit()
    db.refresh(med)
    return {
        "status": "success",
        "message": "Medicine updated",
        "medicine_id": med.medicine_id,
        "medicine_status": med.status,
    }


@app.delete("/medicines/{medicine_id}")
def delete_medicine(medicine_id: int, db: Session = Depends(get_db)):
    med = db.query(Medicine).filter(Medicine.medicine_id == medicine_id).first()
    if not med:
        raise HTTPException(status_code=404, detail="Medicine not found")
    try:
        db.delete(med)
        db.commit()
        return {"status": "success", "message": "Medicine deleted"}
    except Exception:
        db.rollback()
        raise


@app.post("/medicines/{medicine_id}/schedules")
def create_schedule(
    medicine_id: int,
    schedule_data: MedicineScheduleCreate,
    db: Session = Depends(get_db),
):
    if medicine_id != schedule_data.medicine_id:
        raise HTTPException(
            status_code=400,
            detail="Medicine ID in URL and request body must match",
        )
    result = create_medicine_schedule(
        medicine_id=medicine_id,
        dosage=schedule_data.dosage,
        frequency=schedule_data.frequency,
        time_of_day=schedule_data.time_of_day,
        scheduled_time=schedule_data.scheduled_time,
        start_date=schedule_data.start_date,
        end_date=schedule_data.end_date,
        db=db,
    )
    if result["status"] == "error":
        raise HTTPException(status_code=400, detail=result["message"])

    # Automatically generate daily reminders from start_date to end_date;
    # if end_date is not set, generate a 7-day reminder list (duplicate-safe).
    gen_start = schedule_data.start_date
    gen_end = schedule_data.end_date if schedule_data.end_date else gen_start + timedelta(days=6)
    rem_res = generate_reminders(
        schedule_id=result["schedule_id"],
        start_date=gen_start,
        end_date=gen_end,
        db=db,
    )
    result["reminders_created"] = rem_res.get("reminders_created", 0) if isinstance(rem_res, dict) else 0
    return result


@app.get("/medicines/{medicine_id}/schedules")
def get_schedules(medicine_id: int, db: Session = Depends(get_db)):
    result = get_medicine_schedules(medicine_id=medicine_id, db=db)
    if isinstance(result, dict) and result.get("status") == "error":
        raise HTTPException(status_code=404, detail=result["message"])
    return {
        "status": "success",
        "medicine_id": medicine_id,
        "total_schedules": len(result),
        "schedules": result,
    }


# =====================================================================
# REMINDERS & HISTORY
# =====================================================================

@app.post("/schedules/{schedule_id}/generate-reminders")
def create_reminders(
    schedule_id: int,
    start_date: date,
    end_date: date,
    db: Session = Depends(get_db),
):
    result = generate_reminders(
        schedule_id=schedule_id,
        start_date=start_date,
        end_date=end_date,
        db=db,
    )
    if result["status"] == "error":
        raise HTTPException(status_code=400, detail=result["message"])
    return result


@app.get("/reminders")
def list_reminders(
    patient_id: int,
    target_date: date | None = None,
    db: Session = Depends(get_db),
):
    query = (
        db.query(Reminder, MedicineSchedule, Medicine)
        .join(MedicineSchedule, Reminder.schedule_id == MedicineSchedule.schedule_id)
        .join(Medicine, MedicineSchedule.medicine_id == Medicine.medicine_id)
        .filter(Medicine.patient_id == patient_id)
    )
    if target_date:
        start_dt = datetime.combine(target_date, datetime.min.time())
        end_dt = datetime.combine(target_date, datetime.max.time())
        query = query.filter(Reminder.due_at >= start_dt, Reminder.due_at <= end_dt)

    rows = query.order_by(Reminder.due_at.asc()).all()
    items = [
        {
            "reminder_id": rem.reminder_id,
            "schedule_id": sch.schedule_id,
            "medicine_id": med.medicine_id,
            "medicine_name": med.medicine_name,
            "instructions": med.instructions,
            "dosage": sch.dosage,
            "frequency": sch.frequency,
            "time_of_day": sch.time_of_day or "MORNING",
            "scheduled_time": str(sch.scheduled_time),
            "due_at": rem.due_at.strftime("%Y-%m-%d %H:%M:%S"),
            "status": rem.status,
            "snoozed_until": rem.snoozed_until.strftime("%H:%M:%S") if rem.snoozed_until else None,
            "action_at": rem.action_at.strftime("%Y-%m-%d %H:%M:%S") if rem.action_at else None,
        }
        for rem, sch, med in rows
    ]
    return {"status": "success", "total_reminders": len(items), "reminders": items}


@app.put("/reminders/{reminder_id}/status")
def update_reminder_status(
    reminder_id: int,
    payload: ReminderStatusUpdate,
    db: Session = Depends(get_db),
):
    rem = db.query(Reminder).filter(Reminder.reminder_id == reminder_id).first()
    if not rem:
        raise HTTPException(status_code=404, detail="Reminder not found")

    now = datetime.now()
    rem.status = payload.status
    rem.action_at = now
    if payload.status == "SNOOZED":
        rem.snoozed_until = now + timedelta(minutes=payload.snooze_minutes)
    else:
        rem.snoozed_until = None

    event_action = "MARKED_MISSED" if payload.status == "MISSED" else payload.status
    if event_action in ("TAKEN", "SNOOZED", "SKIPPED", "MARKED_MISSED"):
        db.add(
            ReminderEvent(
                reminder_id=rem.reminder_id,
                action=event_action,
                action_by=payload.action_by,
                notes=payload.notes or f"Updated to {payload.status}",
            )
        )

    db.commit()
    db.refresh(rem)
    return {
        "status": "success",
        "reminder_id": rem.reminder_id,
        "reminder_status": rem.status,
        "snoozed_until": rem.snoozed_until.strftime("%H:%M:%S") if rem.snoozed_until else None,
        "action_at": rem.action_at.strftime("%Y-%m-%d %H:%M:%S"),
    }


@app.get("/reminders/history")
def get_reminder_history(patient_id: int, db: Session = Depends(get_db)):
    rows = (
        db.query(ReminderEvent, Reminder, MedicineSchedule, Medicine)
        .join(Reminder, ReminderEvent.reminder_id == Reminder.reminder_id)
        .join(MedicineSchedule, Reminder.schedule_id == MedicineSchedule.schedule_id)
        .join(Medicine, MedicineSchedule.medicine_id == Medicine.medicine_id)
        .filter(Medicine.patient_id == patient_id)
        .order_by(ReminderEvent.action_at.desc())
        .all()
    )
    items = [
        {
            "event_id": ev.event_id,
            "reminder_id": ev.reminder_id,
            "medicine_name": med.medicine_name,
            "dosage": sch.dosage,
            "action": ev.action,
            "action_by": ev.action_by,
            "action_at": ev.action_at.strftime("%Y-%m-%d %H:%M:%S") if ev.action_at else None,
            "notes": ev.notes,
        }
        for ev, rem, sch, med in rows
    ]
    return {"status": "success", "total_events": len(items), "events": items}


@app.get("/notifications/status")
def notification_provider_status():
    return {"status": "success", **get_provider_status()}


@app.post("/reminders/{reminder_id}/notify")
def notify_reminder(
    reminder_id: int,
    payload: ReminderNotifyRequest,
    db: Session = Depends(get_db),
):
    result = send_reminder_notification(
        reminder_id=reminder_id,
        channel=payload.channel,
        db=db,
        phone_override=payload.phone,
        lang=payload.lang,
    )
    if result["status"] == "error":
        raise HTTPException(status_code=400, detail=result["message"])
    return result


# =====================================================================
# HEALTH TRENDS (CONFIRMED TEST RESULTS ONLY)
# =====================================================================

@app.get("/trends/metrics")
def get_health_trends(patient_id: int, db: Session = Depends(get_db)):
    rows = (
        db.query(ReportTestResult, MedicalReport)
        .join(MedicalReport, ReportTestResult.report_id == MedicalReport.report_id)
        .filter(
            MedicalReport.patient_id == patient_id,
            ReportTestResult.verification_status == "CONFIRMED",
        )
        .order_by(MedicalReport.report_date.asc(), MedicalReport.uploaded_at.asc())
        .all()
    )

    metrics: dict[str, dict] = {}
    for res, rep in rows:
        if res.numeric_value is None:
            continue
        name = res.test_name.strip()
        if name not in metrics:
            low, high = 0.0, 100.0
            m = re.search(r"(\d+(?:\.\d+)?)\s*[-–to]+\s*(\d+(?:\.\d+)?)", str(res.reference_range or ""), re.IGNORECASE)
            if m:
                low, high = float(m.group(1)), float(m.group(2))
            metrics[name] = {
                "unit": res.unit or "",
                "low": low,
                "high": high,
                "category": "Confirmed Report",
                "points": [],
            }
        dt = str(rep.report_date or rep.uploaded_at.date())
        metrics[name]["points"].append(
            {
                "date": dt,
                "value": float(res.numeric_value),
                "report_id": rep.report_id,
            }
        )

    return {"status": "success", "total_metrics": len(metrics), "metrics": metrics}


# =====================================================================
# PROFILE, CONSENTS, CAREGIVER CONNECTIONS & ADMIN
# =====================================================================

@app.get("/users/{user_id}/profile")
def get_user_profile(user_id: int, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.user_id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    prof = db.query(PatientProfile).filter(PatientProfile.user_id == user_id).first()
    return {
        "status": "success",
        "user": {
            "user_id": user.user_id,
            "full_name": user.full_name,
            "email": user.email,
            "phone": user.phone,
            "account_type": user.account_type,
            "is_active": user.is_active,
        },
        "profile": {
            "date_of_birth": str(prof.date_of_birth) if prof and prof.date_of_birth else None,
            "gender": prof.gender if prof else None,
            "preferred_language": prof.preferred_language if prof else "ENGLISH",
            "address": prof.address if prof else None,
            "emergency_contact_name": prof.emergency_contact_name if prof else None,
            "emergency_contact_phone": prof.emergency_contact_phone if prof else None,
            "timezone": prof.timezone if prof else "Asia/Kolkata",
        },
    }


@app.put("/users/{user_id}/profile")
def update_user_profile(user_id: int, payload: PatientProfileUpdate, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.user_id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if payload.full_name is not None:
        user.full_name = payload.full_name
    if payload.phone is not None:
        user.phone = payload.phone

    prof = db.query(PatientProfile).filter(PatientProfile.user_id == user_id).first()
    if not prof:
        prof = PatientProfile(user_id=user_id)
        db.add(prof)

    for field in (
        "date_of_birth",
        "gender",
        "preferred_language",
        "address",
        "emergency_contact_name",
        "emergency_contact_phone",
        "timezone",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(prof, field, val)

    db.commit()
    return {"status": "success", "message": "Profile updated successfully"}


@app.get("/consents")
def list_consents(user_id: int, db: Session = Depends(get_db)):
    rows = db.query(ConsentRecord).filter(ConsentRecord.user_id == user_id).all()
    return {
        "status": "success",
        "consents": [
            {
                "consent_id": c.consent_id,
                "user_id": c.user_id,
                "grantee_user_id": c.grantee_user_id,
                "consent_type": c.consent_type,
                "channel": c.channel,
                "status": c.status,
                "notice_version": c.notice_version,
                "granted_at": str(c.granted_at) if c.granted_at else None,
                "withdrawn_at": str(c.withdrawn_at) if c.withdrawn_at else None,
            }
            for c in rows
        ],
    }


@app.put("/consents/{consent_id}")
def update_consent(consent_id: int, payload: ConsentUpdate, db: Session = Depends(get_db)):
    rec = db.query(ConsentRecord).filter(ConsentRecord.consent_id == consent_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Consent record not found")
    rec.status = payload.status
    if payload.status == "GRANTED":
        rec.granted_at = datetime.now()
    elif payload.status == "WITHDRAWN":
        rec.withdrawn_at = datetime.now()
    db.commit()
    return {"status": "success", "consent_id": rec.consent_id, "consent_status": rec.status}


@app.post("/notifications/preferences")
def set_notification_preference(payload: NotificationPrefToggle, db: Session = Depends(get_db)):
    consent_type = "REMINDER_CHANNEL" if payload.channel == "EMAIL" else "PHONE_USAGE"
    rec = (
        db.query(ConsentRecord)
        .filter(ConsentRecord.user_id == payload.user_id, ConsentRecord.channel == payload.channel)
        .order_by(ConsentRecord.consent_id.desc())
        .first()
    )
    new_status = "GRANTED" if payload.enabled else "WITHDRAWN"
    if not rec:
        rec = ConsentRecord(
            user_id=payload.user_id,
            consent_type=consent_type,
            channel=payload.channel,
            status=new_status,
            notice_version="v1.0",
            granted_at=datetime.now() if payload.enabled else None,
            withdrawn_at=None if payload.enabled else datetime.now(),
        )
        db.add(rec)
    else:
        rec.status = new_status
        if payload.enabled:
            rec.granted_at = datetime.now()
        else:
            rec.withdrawn_at = datetime.now()
    db.commit()
    return {"status": "success", "channel": payload.channel, "enabled": payload.enabled}


@app.get("/notifications/preferences")
def get_notification_preferences(user_id: int, db: Session = Depends(get_db)):
    email_rec = (
        db.query(ConsentRecord)
        .filter(ConsentRecord.user_id == user_id, ConsentRecord.channel == "EMAIL")
        .order_by(ConsentRecord.consent_id.desc())
        .first()
    )
    sms_rec = (
        db.query(ConsentRecord)
        .filter(ConsentRecord.user_id == user_id, ConsentRecord.channel == "SMS")
        .order_by(ConsentRecord.consent_id.desc())
        .first()
    )
    return {
        "status": "success",
        "email_enabled": bool(email_rec and email_rec.status == "GRANTED"),
        "sms_enabled": bool(sms_rec and sms_rec.status == "GRANTED"),
    }


@app.get("/caregiver/connections")
def list_caregiver_connections(user_id: int | None = None, db: Session = Depends(get_db)):
    query = db.query(CaregiverConnection)
    if user_id is not None:
        query = query.filter(
            (CaregiverConnection.patient_id == user_id) | (CaregiverConnection.caregiver_id == user_id)
        )
    rows = query.all()
    users = {u.user_id: u.full_name for u in db.query(User).all()}
    return {
        "status": "success",
        "connections": [
            {
                "connection_id": c.connection_id,
                "patient_id": c.patient_id,
                "patient_name": users.get(c.patient_id, f"User #{c.patient_id}"),
                "caregiver_id": c.caregiver_id,
                "caregiver_name": users.get(c.caregiver_id, f"User #{c.caregiver_id}"),
                "status": c.status,
                "approved_at": str(c.approved_at) if c.approved_at else None,
            }
            for c in rows
        ],
    }


@app.post("/caregiver/connections")
def invite_caregiver(payload: CaregiverInviteCreate, db: Session = Depends(get_db)):
    caregiver = db.query(User).filter(User.email == payload.caregiver_email).first()
    if not caregiver:
        raise HTTPException(status_code=404, detail="No registered user found with that email address")
    if caregiver.user_id == payload.patient_id:
        raise HTTPException(status_code=400, detail="You cannot invite yourself as a caregiver")
    existing = db.query(CaregiverConnection).filter(
        CaregiverConnection.patient_id == payload.patient_id,
        CaregiverConnection.caregiver_id == caregiver.user_id,
    ).first()
    if existing:
        raise HTTPException(status_code=409, detail=f"Connection already exists (status: {existing.status})")
    conn = CaregiverConnection(
        patient_id=payload.patient_id,
        caregiver_id=caregiver.user_id,
        invited_by=payload.invited_by,
        status="PENDING",
    )
    db.add(conn)
    db.commit()
    db.refresh(conn)
    return {
        "status": "success",
        "message": "Caregiver invitation created",
        "connection_id": conn.connection_id,
        "caregiver_name": caregiver.full_name,
        "connection_status": conn.status,
    }


@app.put("/caregiver/connections/{connection_id}")
def update_caregiver_connection(
    connection_id: int,
    payload: CaregiverConnectionUpdate,
    db: Session = Depends(get_db),
):
    conn = db.query(CaregiverConnection).filter(CaregiverConnection.connection_id == connection_id).first()
    if not conn:
        raise HTTPException(status_code=404, detail="Connection not found")
    conn.status = payload.status
    if payload.status == "APPROVED":
        conn.approved_at = datetime.now()
    db.commit()
    return {"status": "success", "connection_id": conn.connection_id, "connection_status": conn.status}


@app.get("/caregiver/{caregiver_id}/patients")
def list_caregiver_patients(caregiver_id: int, db: Session = Depends(get_db)):
    conns = db.query(CaregiverConnection).filter(CaregiverConnection.caregiver_id == caregiver_id).all()
    items = []
    for c in conns:
        pat = db.query(User).filter(User.user_id == c.patient_id).first()
        prof = db.query(PatientProfile).filter(PatientProfile.user_id == c.patient_id).first()
        items.append(
            {
                "connection_id": c.connection_id,
                "patient_id": c.patient_id,
                "full_name": pat.full_name if pat else f"Patient #{c.patient_id}",
                "status": c.status,
                "address": prof.address if prof else None,
                "preferred_language": prof.preferred_language if prof else "ENGLISH",
            }
        )
    return {"status": "success", "patients": items}


@app.get("/admin/users")
def admin_list_users(db: Session = Depends(get_db)):
    users = db.query(User).order_by(User.user_id.asc()).all()
    return {
        "status": "success",
        "users": [
            {
                "user_id": u.user_id,
                "full_name": u.full_name,
                "email": u.email,
                "phone": u.phone,
                "account_type": u.account_type,
                "is_active": u.is_active,
            }
            for u in users
        ],
    }


@app.get("/admin/stats")
def admin_stats(db: Session = Depends(get_db)):
    users = db.query(User).all()
    reports = db.query(MedicalReport).all()
    return {
        "status": "success",
        "stats": {
            "total_users": len(users),
            "patients": sum(1 for u in users if u.account_type == "PATIENT"),
            "caregivers": sum(1 for u in users if u.account_type == "CAREGIVER"),
            "admins": sum(1 for u in users if u.account_type == "ADMIN"),
            "active_users": sum(1 for u in users if u.is_active),
            "total_reports": len(reports),
            "pending_reports": sum(1 for r in reports if r.processing_status in ("UPLOADED", "NEEDS_REVIEW")),
            "total_medicines": db.query(Medicine).count(),
            "total_reminders": db.query(Reminder).count(),
            "active_consents": db.query(ConsentRecord).filter(ConsentRecord.status == "GRANTED").count(),
            "approved_links": db.query(CaregiverConnection).filter(CaregiverConnection.status == "APPROVED").count(),
            "total_audit_logs": db.query(AdminAuditLog).count(),
        },
        "notifications": get_provider_status(),
    }


@app.put("/admin/users/{target_user_id}/status")
def admin_update_user_status(
    target_user_id: int,
    payload: AdminUserStatusUpdate,
    db: Session = Depends(get_db),
):
    target = db.query(User).filter(User.user_id == target_user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found")
    prev = bool(target.is_active)
    target.is_active = payload.is_active
    db.add(
        AdminAuditLog(
            admin_user_id=payload.admin_user_id,
            action="UPDATE_USER_STATUS",
            entity_type="USER",
            entity_id=target.user_id,
            target_user_id=target.user_id,
            details={"from_active": prev, "to_active": payload.is_active, "email": target.email},
        )
    )
    db.commit()
    return {"status": "success", "user_id": target.user_id, "is_active": target.is_active}


@app.put("/admin/users/{target_user_id}/role")
def admin_update_user_role(
    target_user_id: int,
    payload: AdminUserRoleUpdate,
    db: Session = Depends(get_db),
):
    target = db.query(User).filter(User.user_id == target_user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found")
    prev_role = target.account_type
    target.account_type = payload.account_type
    db.add(
        AdminAuditLog(
            admin_user_id=payload.admin_user_id,
            action="UPDATE_USER_ROLE",
            entity_type="USER",
            entity_id=target.user_id,
            target_user_id=target.user_id,
            details={"from_role": prev_role, "to_role": payload.account_type, "email": target.email},
        )
    )
    db.commit()
    return {"status": "success", "user_id": target.user_id, "account_type": target.account_type}


@app.get("/admin/audit-logs")
def admin_list_audit_logs(db: Session = Depends(get_db)):
    logs = db.query(AdminAuditLog).order_by(AdminAuditLog.created_at.desc()).all()
    return {
        "status": "success",
        "audit_logs": [
            {
                "log_id": l.log_id,
                "admin_user_id": l.admin_user_id,
                "action": l.action,
                "entity_type": l.entity_type,
                "entity_id": l.entity_id,
                "target_user_id": l.target_user_id,
                "details": l.details,
                "created_at": str(l.created_at) if l.created_at else None,
            }
            for l in logs
        ],
    }
