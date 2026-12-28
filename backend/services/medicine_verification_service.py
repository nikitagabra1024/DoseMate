
from datetime import datetime

from sqlalchemy.orm import Session

from models import ExtractedMedicine


def verify_extracted_medicine(
    extracted_medicine_id: int,
    confirmed_by: int,
    db: Session,
    medicine_name: str = None,
    dosage: str = None,
    frequency: str = None,
    instructions: str = None,
    verification_status: str = "CONFIRMED"
):

    medicine = db.query(ExtractedMedicine).filter(
        ExtractedMedicine.extracted_medicine_id == extracted_medicine_id
    ).first()

    if not medicine:
        return {
            "status": "error",
            "message": "Extracted medicine not found"
        }

    if verification_status not in [
        "CONFIRMED",
        "NEEDS_REVIEW",
        "REJECTED"
    ]:
        return {
            "status": "error",
            "message": "Invalid verification status"
        }

    try:
        if medicine_name is not None:
            medicine.medicine_name = medicine_name
        if dosage is not None:
            medicine.dosage = dosage
        if frequency is not None:
            medicine.frequency = frequency
        if instructions is not None:
            medicine.instructions = instructions

        medicine.verification_status = verification_status
        medicine.confirmed_by = confirmed_by

        if verification_status == "CONFIRMED":
            medicine.confirmed_at = datetime.now()
        else:
            medicine.confirmed_at = None

        db.commit()
        db.refresh(medicine)

        return {
            "status": "success",
            "message": "Medicine verification updated successfully",
            "extracted_medicine_id": medicine.extracted_medicine_id,
            "medicine_name": medicine.medicine_name,
            "dosage": medicine.dosage,
            "frequency": medicine.frequency,
            "instructions": medicine.instructions,
            "verification_status": medicine.verification_status
        }

    except Exception:
        db.rollback()
        raise
