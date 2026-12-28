from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from database import get_db
from models import (
    AdminAuditLog,
    CaregiverConnection,
    MedicalReport,
    Medicine,
    MedicineSchedule,
    User,
)
from schemas import (
    AdminUserStatusUpdate,
    CaregiverConnectionCreate,
    CaregiverConnectionStatusUpdate,
    MedicineCreate,
    MedicineScheduleUpdate,
    MedicineUpdate,
    ReportUpdate,
)
from services.explanation_service import get_report_explanations
from services.report_service import resolve_safe_report_path
from utils.security import (
    ensure_patient_access,
    get_current_user,
    get_token_payload,
    log_admin_action,
    require_admin,
    revoke_token,
)

router = APIRouter()


# =====================================================
# HEALTH CHECK
# =====================================================

@router.get("/health", tags=["System"])
def health_check(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {"status": "healthy", "database": "connected"}
    except Exception:
        raise HTTPException(status_code=503, detail="Database unavailable")


# =====================================================
# AUTH SESSION MANAGEMENT
# =====================================================

@router.post("/auth/logout", tags=["Auth"])
def logout(payload: dict = Depends(get_token_payload)):
    revoke_token(payload)
    return {
        "status": "success",
        "message": "Logged out successfully. Token has been revoked.",
    }


@router.get("/auth/me", tags=["Auth"])
def get_me(current_user: User = Depends(get_current_user)):
    return {
        "status": "success",
        "user": {
            "user_id": current_user.user_id,
            "full_name": current_user.full_name,
            "email": current_user.email,
            "phone": current_user.phone,
            "account_type": current_user.account_type,
            "is_active": current_user.is_active,
            "created_at": current_user.created_at,
        },
    }


# =====================================================
# PROTECTED REPORT METADATA, FILE DOWNLOAD & EXPLANATIONS
# =====================================================

@router.get("/reports/{report_id}", tags=["Reports"])
def get_report(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = db.query(MedicalReport).filter(MedicalReport.report_id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Medical report not found")
    ensure_patient_access(current_user, report.patient_id, db)

    return {
        "status": "success",
        "report": {
            "report_id": report.report_id,
            "patient_id": report.patient_id,
            "uploaded_by": report.uploaded_by,
            "file_name": report.file_name,
            "file_type": report.file_type,
            "report_date": report.report_date,
            "report_type": report.report_type,
            "processing_status": report.processing_status,
            "uploaded_at": report.uploaded_at,
        },
    }


@router.patch("/reports/{report_id}", tags=["Reports"])
def update_report(
    report_id: int,
    update_data: ReportUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = db.query(MedicalReport).filter(MedicalReport.report_id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Medical report not found")
    ensure_patient_access(current_user, report.patient_id, db)

    data = update_data.model_dump(exclude_unset=True)
    if "report_date" in data:
        report.report_date = data["report_date"]
    if "report_type" in data and data["report_type"] is not None:
        report.report_type = data["report_type"]

    db.commit()
    db.refresh(report)
    return {
        "status": "success",
        "message": "Report updated successfully",
        "report_id": report.report_id,
        "report_date": report.report_date,
        "report_type": report.report_type,
    }


@router.get("/reports/{report_id}/file", tags=["Reports"])
def download_report_file(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = db.query(MedicalReport).filter(MedicalReport.report_id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Medical report not found")
    ensure_patient_access(current_user, report.patient_id, db)

    safe_path = resolve_safe_report_path(report.file_path)
    media_types = {
        "PDF": "application/pdf",
        "PNG": "image/png",
        "JPG": "image/jpeg",
        "JPEG": "image/jpeg",
    }
    return FileResponse(
        path=safe_path,
        media_type=media_types.get(report.file_type, "application/octet-stream"),
        filename=report.file_name,
    )


@router.get("/reports/{report_id}/explanations", tags=["Explanations"])
def list_report_explanations(
    report_id: int,
    language_code: Literal["EN", "HI", "MR"] | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = db.query(MedicalReport).filter(MedicalReport.report_id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Medical report not found")
    ensure_patient_access(current_user, report.patient_id, db)

    return get_report_explanations(report_id=report_id, db=db, language_code=language_code)


# =====================================================
# MEDICINE MANAGEMENT CRUD
# =====================================================

def _serialize_medicine(med: Medicine) -> dict:
    return {
        "medicine_id": med.medicine_id,
        "patient_id": med.patient_id,
        "source_report_id": med.source_report_id,
        "source_extracted_medicine_id": med.source_extracted_medicine_id,
        "medicine_name": med.medicine_name,
        "medicine_form": med.medicine_form,
        "instructions": med.instructions,
        "status": med.status,
        "confirmed_by": med.confirmed_by,
        "confirmed_at": med.confirmed_at,
        "created_at": med.created_at,
    }


@router.post("/medicines", status_code=201, tags=["Medicines"])
def create_medicine(
    data: MedicineCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_patient_access(current_user, data.patient_id, db)
    if not db.query(User).filter(User.user_id == data.patient_id).first():
        raise HTTPException(status_code=404, detail="Patient user not found")

    med = Medicine(
        patient_id=data.patient_id,
        medicine_name=data.medicine_name.strip(),
        medicine_form=data.medicine_form.strip() if data.medicine_form else None,
        instructions=data.instructions,
        status=data.status,
        confirmed_by=current_user.user_id,
    )
    db.add(med)
    db.commit()
    db.refresh(med)
    return {
        "status": "success",
        "message": "Medicine added successfully",
        "medicine": _serialize_medicine(med),
    }


@router.get("/medicines", tags=["Medicines"])
def list_medicines(
    patient_id: int,
    status_filter: Literal["ACTIVE", "PAUSED", "COMPLETED", "STOPPED"] | None = Query(
        default=None, alias="status"
    ),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_patient_access(current_user, patient_id, db)
    query = db.query(Medicine).filter(Medicine.patient_id == patient_id)
    if status_filter:
        query = query.filter(Medicine.status == status_filter)
    meds = query.order_by(Medicine.created_at.desc()).all()
    return {
        "status": "success",
        "patient_id": patient_id,
        "total_medicines": len(meds),
        "medicines": [_serialize_medicine(m) for m in meds],
    }


@router.get("/medicines/{medicine_id}", tags=["Medicines"])
def get_medicine(
    medicine_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    med = db.query(Medicine).filter(Medicine.medicine_id == medicine_id).first()
    if not med:
        raise HTTPException(status_code=404, detail="Medicine not found")
    ensure_patient_access(current_user, med.patient_id, db)
    return {"status": "success", "medicine": _serialize_medicine(med)}


@router.put("/medicines/{medicine_id}", tags=["Medicines"])
def update_medicine(
    medicine_id: int,
    update_data: MedicineUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    med = db.query(Medicine).filter(Medicine.medicine_id == medicine_id).first()
    if not med:
        raise HTTPException(status_code=404, detail="Medicine not found")
    ensure_patient_access(current_user, med.patient_id, db)

    data = update_data.model_dump(exclude_unset=True)
    if "medicine_name" in data and data["medicine_name"] is not None:
        med.medicine_name = data["medicine_name"].strip()
    if "medicine_form" in data:
        med.medicine_form = data["medicine_form"].strip() if data["medicine_form"] else None
    if "instructions" in data:
        med.instructions = data["instructions"]
    if "status" in data and data["status"] is not None:
        med.status = data["status"]

    db.commit()
    db.refresh(med)
    return {
        "status": "success",
        "message": "Medicine updated successfully",
        "medicine": _serialize_medicine(med),
    }


@router.delete("/medicines/{medicine_id}", tags=["Medicines"])
def delete_medicine(
    medicine_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    med = db.query(Medicine).filter(Medicine.medicine_id == medicine_id).first()
    if not med:
        raise HTTPException(status_code=404, detail="Medicine not found")
    ensure_patient_access(current_user, med.patient_id, db)

    db.delete(med)
    db.commit()
    return {
        "status": "success",
        "message": "Medicine deleted successfully",
        "medicine_id": medicine_id,
    }


# =====================================================
# SCHEDULE UPDATE / DELETE
# =====================================================

@router.put("/schedules/{schedule_id}", tags=["Schedules"])
def update_schedule(
    schedule_id: int,
    update_data: MedicineScheduleUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    schedule = db.query(MedicineSchedule).filter(
        MedicineSchedule.schedule_id == schedule_id
    ).first()
    if not schedule:
        raise HTTPException(status_code=404, detail="Medicine schedule not found")

    med = db.query(Medicine).filter(Medicine.medicine_id == schedule.medicine_id).first()
    if not med:
        raise HTTPException(status_code=404, detail="Parent medicine not found")
    ensure_patient_access(current_user, med.patient_id, db)

    data = update_data.model_dump(exclude_unset=True)
    new_start = data.get("start_date", schedule.start_date)
    new_end = data.get("end_date", schedule.end_date)
    if new_end and new_end < new_start:
        raise HTTPException(status_code=400, detail="End date cannot be before start date")

    for field, value in data.items():
        setattr(schedule, field, value)

    db.commit()
    db.refresh(schedule)
    return {
        "status": "success",
        "message": "Medicine schedule updated successfully",
        "schedule": {
            "schedule_id": schedule.schedule_id,
            "medicine_id": schedule.medicine_id,
            "dosage": schedule.dosage,
            "frequency": schedule.frequency,
            "time_of_day": schedule.time_of_day,
            "scheduled_time": str(schedule.scheduled_time),
            "start_date": str(schedule.start_date),
            "end_date": str(schedule.end_date) if schedule.end_date else None,
            "is_enabled": schedule.is_enabled,
        },
    }


@router.delete("/schedules/{schedule_id}", tags=["Schedules"])
def delete_schedule(
    schedule_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    schedule = db.query(MedicineSchedule).filter(
        MedicineSchedule.schedule_id == schedule_id
    ).first()
    if not schedule:
        raise HTTPException(status_code=404, detail="Medicine schedule not found")

    med = db.query(Medicine).filter(Medicine.medicine_id == schedule.medicine_id).first()
    if not med:
        raise HTTPException(status_code=404, detail="Parent medicine not found")
    ensure_patient_access(current_user, med.patient_id, db)

    db.delete(schedule)
    db.commit()
    return {
        "status": "success",
        "message": "Medicine schedule deleted successfully",
        "schedule_id": schedule_id,
    }


# =====================================================
# CAREGIVER CONNECTIONS
# =====================================================

@router.post("/caregivers/connections", status_code=201, tags=["Caregivers"])
def create_caregiver_connection(
    data: CaregiverConnectionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.account_type != "ADMIN" and current_user.user_id not in (
        data.patient_id,
        data.caregiver_id,
    ):
        raise HTTPException(
            status_code=403,
            detail="Only the patient, caregiver, or admin can initiate a connection",
        )

    patient = db.query(User).filter(User.user_id == data.patient_id).first()
    caregiver = db.query(User).filter(User.user_id == data.caregiver_id).first()
    if not patient or patient.account_type != "PATIENT":
        raise HTTPException(status_code=404, detail="Patient account not found")
    if not caregiver or caregiver.account_type != "CAREGIVER":
        raise HTTPException(status_code=404, detail="Caregiver account not found")

    existing = (
        db.query(CaregiverConnection)
        .filter(
            CaregiverConnection.patient_id == data.patient_id,
            CaregiverConnection.caregiver_id == data.caregiver_id,
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=409, detail="Caregiver connection already exists")

    conn = CaregiverConnection(
        patient_id=data.patient_id,
        caregiver_id=data.caregiver_id,
        invited_by=current_user.user_id,
        status="PENDING",
    )
    db.add(conn)
    db.commit()
    db.refresh(conn)
    return {
        "status": "success",
        "connection": {
            "connection_id": conn.connection_id,
            "patient_id": conn.patient_id,
            "caregiver_id": conn.caregiver_id,
            "invited_by": conn.invited_by,
            "status": conn.status,
            "created_at": conn.created_at,
        },
    }


@router.get("/caregivers/connections", tags=["Caregivers"])
def list_caregiver_connections(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(CaregiverConnection)
    if current_user.account_type == "PATIENT":
        query = query.filter(CaregiverConnection.patient_id == current_user.user_id)
    elif current_user.account_type == "CAREGIVER":
        query = query.filter(CaregiverConnection.caregiver_id == current_user.user_id)

    conns = query.order_by(CaregiverConnection.created_at.desc()).all()
    return {
        "status": "success",
        "total_connections": len(conns),
        "connections": [
            {
                "connection_id": c.connection_id,
                "patient_id": c.patient_id,
                "caregiver_id": c.caregiver_id,
                "invited_by": c.invited_by,
                "status": c.status,
                "created_at": c.created_at,
                "approved_at": c.approved_at,
            }
            for c in conns
        ],
    }


@router.put("/caregivers/connections/{connection_id}/status", tags=["Caregivers"])
def update_caregiver_connection_status(
    connection_id: int,
    update_data: CaregiverConnectionStatusUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conn = (
        db.query(CaregiverConnection)
        .filter(CaregiverConnection.connection_id == connection_id)
        .first()
    )
    if not conn:
        raise HTTPException(status_code=404, detail="Caregiver connection not found")

    if current_user.account_type == "ADMIN":
        pass
    elif current_user.user_id == conn.patient_id:
        pass
    elif current_user.user_id == conn.caregiver_id and update_data.status == "REVOKED":
        pass
    else:
        raise HTTPException(
            status_code=403,
            detail="Only the patient or admin can approve or reject caregiver connections",
        )

    conn.status = update_data.status
    conn.approved_at = datetime.now() if update_data.status == "APPROVED" else None
    db.commit()
    db.refresh(conn)
    return {
        "status": "success",
        "connection_id": conn.connection_id,
        "connection_status": conn.status,
        "approved_at": conn.approved_at,
    }


# =====================================================
# ADMIN ENDPOINTS
# =====================================================

@router.get("/admin/users", tags=["Admin"])
def admin_list_users(
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    users = db.query(User).order_by(User.user_id.asc()).all()
    return {
        "status": "success",
        "total_users": len(users),
        "users": [
            {
                "user_id": u.user_id,
                "full_name": u.full_name,
                "email": u.email,
                "phone": u.phone,
                "account_type": u.account_type,
                "is_active": u.is_active,
                "created_at": u.created_at,
            }
            for u in users
        ],
    }


@router.put("/admin/users/{user_id}/status", tags=["Admin"])
def admin_update_user_status(
    user_id: int,
    update_data: AdminUserStatusUpdate,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    target = db.query(User).filter(User.user_id == user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found")
    if target.user_id == admin_user.user_id and not update_data.is_active:
        raise HTTPException(status_code=400, detail="Admin cannot deactivate their own account")

    target.is_active = update_data.is_active
    log_admin_action(
        db=db,
        admin_user_id=admin_user.user_id,
        action="UPDATE_USER_STATUS",
        entity_type="users",
        entity_id=target.user_id,
        target_user_id=target.user_id,
        details={"is_active": update_data.is_active},
    )
    db.commit()
    db.refresh(target)
    return {
        "status": "success",
        "user_id": target.user_id,
        "is_active": target.is_active,
    }


@router.get("/admin/audit-logs", tags=["Admin"])
def admin_list_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    logs = (
        db.query(AdminAuditLog)
        .order_by(AdminAuditLog.created_at.desc())
        .limit(limit)
        .all()
    )
    return {
        "status": "success",
        "total_logs": len(logs),
        "audit_logs": [
            {
                "log_id": log.log_id,
                "admin_user_id": log.admin_user_id,
                "action": log.action,
                "entity_type": log.entity_type,
                "entity_id": log.entity_id,
                "target_user_id": log.target_user_id,
                "details": log.details,
                "created_at": log.created_at,
            }
            for log in logs
        ],
    }
