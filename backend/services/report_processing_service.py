
from sqlalchemy.orm import Session

from models import MedicalReport, ReportExtraction
from services.ocr_service import extract_text


def process_medical_report(report_id: int, db: Session):

    # Find the uploaded report
    report = db.query(MedicalReport).filter(
        MedicalReport.report_id == report_id
    ).first()

    if not report:
        return {
            "status": "error",
            "message": "Medical report not found"
        }

    try:
        # Update report status
        report.processing_status = "PROCESSING"
        db.commit()

        # Extract text using OCR
        extracted_text = extract_text(
            report.file_path,
            report.file_type
        )

        if not extracted_text.strip():
            report.processing_status = "NEEDS_REVIEW"
            extraction_status = "NEEDS_REVIEW"
        else:
            report.processing_status = "NEEDS_REVIEW"
            extraction_status = "NEEDS_REVIEW"

        # Save or update extracted text in database (prevents UNIQUE report_id crash on re-process)
        extraction = db.query(ReportExtraction).filter(
            ReportExtraction.report_id == report.report_id
        ).first()

        if extraction:
            extraction.extracted_text = extracted_text
            extraction.extraction_engine = "PyMuPDF + EasyOCR"
            extraction.extraction_status = extraction_status
        else:
            extraction = ReportExtraction(
                report_id=report.report_id,
                extracted_text=extracted_text,
                extraction_engine="PyMuPDF + EasyOCR",
                extraction_status=extraction_status
            )
            db.add(extraction)

        db.commit()
        db.refresh(extraction)

        return {
            "status": "success",
            "report_id": report.report_id,
            "extraction_id": extraction.extraction_id,
            "extracted_text": extraction.extracted_text,
            "processing_status": report.processing_status
        }

    except Exception:
        db.rollback()
        raise

def get_extracted_report_data(report_id: int, db: Session):

    extraction = db.query(ReportExtraction).filter(
        ReportExtraction.report_id == report_id
    ).first()

    if not extraction:
        return {
            "status": "error",
            "message": "Extracted report data not found"
        }

    return {
        "status": "success",
        "report_id": extraction.report_id,
        "extraction_id": extraction.extraction_id,
        "extracted_text": extraction.extracted_text,
        "extraction_engine": extraction.extraction_engine,
        "confidence_score": extraction.confidence_score,
        "extraction_status": extraction.extraction_status,
        "extracted_at": extraction.extracted_at
    }


from models import ReportTestResult


def get_report_test_results(report_id: int, db: Session):

    results = (
        db.query(ReportTestResult)
        .filter(ReportTestResult.report_id == report_id)
        .all()
    )

    return [
        {
            "result_id": result.result_id,
            "test_name": result.test_name,
            "test_value": result.test_value,
            "numeric_value": result.numeric_value,
            "unit": result.unit,
            "reference_range": result.reference_range,
            "confidence_score": result.confidence_score,
            "verification_status": result.verification_status
        }
        for result in results
    ]
