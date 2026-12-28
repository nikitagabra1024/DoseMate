
from sqlalchemy.orm import Session

from models import (
    MedicalReport,
    ExtractedMedicine,
    Medicine
)


def add_confirmed_medicine(
    extracted_medicine_id: int,
    db: Session
):

    # 1. Find the extracted medicine
    extracted_medicine = db.query(ExtractedMedicine).filter(
        ExtractedMedicine.extracted_medicine_id == extracted_medicine_id
    ).first()

    if not extracted_medicine:
        return {
            "status": "error",
            "error_code": "not_found",
            "message": "Extracted medicine not found"
        }

    # 2. Check whether the medicine is confirmed
    if extracted_medicine.verification_status != "CONFIRMED":
        return {
            "status": "error",
            "error_code": "invalid",
            "message": "Only confirmed medicines can be added"
        }

    # 3. Check whether it has already been added
    existing_medicine = db.query(Medicine).filter(
        Medicine.source_extracted_medicine_id == extracted_medicine_id
    ).first()

    if existing_medicine:
        return {
            "status": "error",
            "error_code": "conflict",
            "message": "This medicine has already been added"
        }

    # 4. Find the original report
    report = db.query(MedicalReport).filter(
        MedicalReport.report_id == extracted_medicine.report_id
    ).first()

    if not report:
        return {
            "status": "error",
            "message": "Medical report not found"
        }

    # 5. Create a medicine record
    try:
        new_medicine = Medicine(
            patient_id=report.patient_id,
            source_report_id=report.report_id,
            source_extracted_medicine_id=extracted_medicine.extracted_medicine_id,
            medicine_name=extracted_medicine.medicine_name,
            instructions=extracted_medicine.instructions,
            confirmed_by=extracted_medicine.confirmed_by
        )

        db.add(new_medicine)
        db.commit()
        db.refresh(new_medicine)

        return {
            "status": "success",
            "message": "Confirmed medicine added successfully",
            "medicine_id": new_medicine.medicine_id,
            "patient_id": new_medicine.patient_id,
            "medicine_name": new_medicine.medicine_name,
            "status_of_medicine": new_medicine.status
        }

    except Exception:
        db.rollback()
        raise
