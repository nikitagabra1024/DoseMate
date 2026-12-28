
import os
import uuid

from fastapi import UploadFile, HTTPException
from sqlalchemy.orm import Session

from models import MedicalReport


# Folder where uploaded reports will be stored
UPLOAD_DIR = "uploads"

# Allowed file extensions
ALLOWED_EXTENSIONS = {
    ".pdf",
    ".jpg",
    ".jpeg",
    ".png"
}

# Maximum file size: 10 MB
MAX_FILE_SIZE = 10 * 1024 * 1024


def upload_report(
    file: UploadFile,
    patient_id: int,
    uploaded_by: int,
    report_type: str,
    db: Session
):

    # Check whether file was selected
    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="No file selected"
        )

    # Get file extension
    extension = os.path.splitext(file.filename)[1].lower()

    # Validate extension
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Only PDF, JPG, JPEG and PNG files are allowed"
        )

    # Map extension to database file type
    file_type = extension.replace(".", "").upper()

    # Create uploads folder if it doesn't exist
    os.makedirs(UPLOAD_DIR, exist_ok=True)

    # Generate unique filename
    unique_filename = f"{uuid.uuid4().hex}{extension}"

    file_path = os.path.join(
        UPLOAD_DIR,
        unique_filename
    )

    # Read file and check size
    file_content = file.file.read()

    if len(file_content) == 0:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is empty"
        )

    if len(file_content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File size must not exceed 10 MB"
        )

    try:
        # Save file
        with open(file_path, "wb") as uploaded_file:
            uploaded_file.write(file_content)

        # Create database record
        new_report = MedicalReport(
            patient_id=patient_id,
            uploaded_by=uploaded_by,
            file_name=file.filename,
            file_path=file_path,
            file_type=file_type,
            report_type=report_type,
            processing_status="UPLOADED"
        )

        db.add(new_report)
        db.commit()
        db.refresh(new_report)

        return new_report

    except Exception:
        db.rollback()

        # Remove saved file if database operation fails
        if os.path.exists(file_path):
            os.remove(file_path)

        raise

def get_patient_reports(patient_id: int, db: Session):
    reports = (
        db.query(MedicalReport)
        .filter(MedicalReport.patient_id == patient_id)
        .order_by(MedicalReport.uploaded_at.desc())
        .all()
    )

    return reports

