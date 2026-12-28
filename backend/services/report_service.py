
import os
import uuid
from datetime import date
from pathlib import Path

from fastapi import UploadFile, HTTPException
from sqlalchemy.orm import Session

from models import MedicalReport, User


BASE_DIR = Path(__file__).resolve().parent.parent
_env_upload_dir = os.getenv("UPLOAD_DIR", "uploads")
UPLOAD_DIR = str(
    Path(_env_upload_dir)
    if os.path.isabs(_env_upload_dir)
    else (BASE_DIR / _env_upload_dir)
)

# Allowed file extensions
ALLOWED_EXTENSIONS = {
    ".pdf",
    ".jpg",
    ".jpeg",
    ".png"
}

# Magic byte signatures for content validation
FILE_SIGNATURES = {
    "PDF": (b"%PDF-",),
    "PNG": (b"\x89PNG\r\n\x1a\n",),
    "JPG": (b"\xff\xd8\xff",),
    "JPEG": (b"\xff\xd8\xff",),
}

# Maximum file size: default 10 MB
MAX_FILE_SIZE = int(os.getenv("MAX_UPLOAD_SIZE_MB", "10")) * 1024 * 1024


def _validate_magic_bytes(file_content: bytes, file_type: str) -> bool:
    signatures = FILE_SIGNATURES.get(file_type, ())
    return any(file_content.startswith(sig) for sig in signatures)


def resolve_safe_report_path(file_path: str) -> str:
    """Resolve stored report path and guard against directory traversal."""
    upload_root = os.path.realpath(UPLOAD_DIR)
    candidate = file_path
    if not os.path.isabs(candidate):
        # Handle relative paths stored from backend/ CWD (e.g., "uploads/<uuid>.pdf")
        backend_candidate = os.path.join(str(BASE_DIR), candidate)
        if os.path.exists(backend_candidate):
            candidate = backend_candidate
        else:
            candidate = os.path.join(upload_root, os.path.basename(candidate))
    resolved = os.path.realpath(candidate)
    if os.path.commonpath([upload_root, resolved]) != upload_root:
        raise HTTPException(status_code=403, detail="Access to requested file path is forbidden")
    if not os.path.isfile(resolved):
        raise HTTPException(status_code=404, detail="Report file not found on server")
    return resolved


def upload_report(
    file: UploadFile,
    patient_id: int,
    uploaded_by: int,
    report_type: str,
    db: Session,
    report_date: date | None = None,
):

    # Check whether file was selected
    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="No file selected"
        )

    safe_original_name = os.path.basename(file.filename).strip()
    if not safe_original_name:
        raise HTTPException(
            status_code=400,
            detail="Invalid file name"
        )

    # Get file extension
    extension = os.path.splitext(safe_original_name)[1].lower()

    # Validate extension
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail="Only PDF, JPG, JPEG and PNG files are allowed"
        )

    # Verify patient and uploader exist
    if not db.query(User).filter(User.user_id == patient_id).first():
        raise HTTPException(status_code=404, detail="Patient user not found")
    if not db.query(User).filter(User.user_id == uploaded_by).first():
        raise HTTPException(status_code=404, detail="Uploader user not found")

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

    # Read up to MAX_FILE_SIZE + 1 bytes to avoid unbounded memory reads
    file_content = file.file.read(MAX_FILE_SIZE + 1)

    if len(file_content) == 0:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is empty"
        )

    if len(file_content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail=f"File size must not exceed {MAX_FILE_SIZE // (1024 * 1024)} MB"
        )

    if not _validate_magic_bytes(file_content, file_type):
        raise HTTPException(
            status_code=415,
            detail=f"File content does not match the declared {file_type} format"
        )

    try:
        # Save file
        with open(file_path, "wb") as uploaded_file:
            uploaded_file.write(file_content)

        # Create database record
        new_report = MedicalReport(
            patient_id=patient_id,
            uploaded_by=uploaded_by,
            file_name=safe_original_name[:255],
            file_path=file_path,
            file_type=file_type,
            report_date=report_date,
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