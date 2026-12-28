
import re

from sqlalchemy.orm import Session

from models import ReportExtraction, ExtractedMedicine


def parse_medicines(extracted_text: str):

    medicines = []

    # Common dosage patterns (ignore lab units like mg/dL, g/dL, IU/L)
    dosage_pattern = (
        r"\b\d+(?:\.\d+)?\s*"
        r"(?:mg|mcg|g|ml|iu|units|%)\b(?!/\s*[a-zA-Z])"
    )

    # Common frequency patterns
    frequency_patterns = [
        r"once daily",
        r"twice daily",
        r"thrice daily",
        r"once weekly",
        r"twice weekly",
        r"once a day",
        r"twice a day",
        r"three times a day",
        r"every \d+ hours",
        r"every night",
        r"before meals",
        r"after meals"
    ]

    for line in extracted_text.splitlines():

        line = line.strip()

        if not line:
            continue

        # Remove numbering such as 1. or 2)
        line = re.sub(r"^\s*\d+[\.)]\s*", "", line)

        # Find dosage
        dosage_match = re.search(
            dosage_pattern,
            line,
            re.IGNORECASE
        )

        if not dosage_match:
            continue

        dosage = dosage_match.group(0).strip()

        # Medicine name appears before the dosage
        medicine_name = line[:dosage_match.start()].strip()

        if not medicine_name:
            continue

        # Find frequency
        frequency = None

        for pattern in frequency_patterns:

            match = re.search(pattern, line, re.IGNORECASE)

            if match:
                frequency = match.group(0)
                break

        # Preserve the original line as instructions
        instructions = line

        medicines.append({
            "medicine_name": medicine_name,
            "dosage": dosage,
            "frequency": frequency,
            "instructions": instructions
        })

    return medicines


def save_extracted_medicines(report_id: int, db: Session):

    extraction = db.query(ReportExtraction).filter(
        ReportExtraction.report_id == report_id
    ).first()

    if not extraction:
        return {
            "status": "error",
            "message": "OCR extraction not found for this report"
        }

    parsed_medicines = parse_medicines(
        extraction.extracted_text or ""
    )

    if not parsed_medicines:
        return {
            "status": "success",
            "report_id": report_id,
            "total_medicines": 0,
            "message": "No medicines identified. Manual review is required."
        }

    try:
        existing_keys = {
            (
                (row.medicine_name or "").strip().lower(),
                (row.dosage or "").strip().lower(),
            )
            for row in db.query(ExtractedMedicine)
            .filter(ExtractedMedicine.report_id == report_id)
            .all()
        }

        added_count = 0
        for medicine in parsed_medicines:
            key = (
                medicine["medicine_name"].strip().lower(),
                medicine["dosage"].strip().lower(),
            )
            if key in existing_keys:
                continue
            existing_keys.add(key)

            new_medicine = ExtractedMedicine(
                report_id=report_id,
                medicine_name=medicine["medicine_name"],
                dosage=medicine["dosage"],
                frequency=medicine["frequency"],
                instructions=medicine["instructions"],
                verification_status="PENDING"
            )

            db.add(new_medicine)
            added_count += 1

        db.commit()

        return {
            "status": "success",
            "report_id": report_id,
            "total_medicines": added_count,
            "message": "Medicines extracted and saved for verification"
        }

    except Exception:
        db.rollback()
        raise



def get_extracted_medicines(report_id: int, db: Session):

    medicines = (
        db.query(ExtractedMedicine)
        .filter(ExtractedMedicine.report_id == report_id)
        .all()
    )

    return [
        {
            "extracted_medicine_id": medicine.extracted_medicine_id,
            "report_id": medicine.report_id,
            "medicine_name": medicine.medicine_name,
            "dosage": medicine.dosage,
            "frequency": medicine.frequency,
            "instructions": medicine.instructions,
            "confidence_score": medicine.confidence_score,
            "verification_status": medicine.verification_status
        }
        for medicine in medicines
    ]


from datetime import datetime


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

    if medicine.verification_status != "PENDING":
        return {
            "status": "error",
            "message": "Medicine has already been reviewed"
        }

    if verification_status not in ["CONFIRMED", "NEEDS_REVIEW", "REJECTED"]:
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

        if verification_status == "CONFIRMED":
            medicine.confirmed_by = confirmed_by
            medicine.confirmed_at = datetime.now()
        else:
            medicine.confirmed_by = None
            medicine.confirmed_at = None

        db.commit()
        db.refresh(medicine)

        return {
            "status": "success",
            "message": "Medicine verification updated",
            "extracted_medicine_id": medicine.extracted_medicine_id,
            "medicine_name": medicine.medicine_name,
            "dosage": medicine.dosage,
            "frequency": medicine.frequency,
            "verification_status": medicine.verification_status
        }

    except Exception:
        db.rollback()
        raise
