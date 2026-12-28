
import logging
from sqlalchemy.orm import Session

from models import MedicalReport, ReportExtraction
from services.ocr_service import extract_text
from services.report_service import resolve_safe_report_path

logger = logging.getLogger("dosemate.ocr")


def process_medical_report(report_id: int, db: Session):

    # Find the uploaded report
    report = db.query(MedicalReport).filter(
        MedicalReport.report_id == report_id
    ).first()

    if not report:
        return {
            "status": "error",
            "error_code": "not_found",
            "message": "Medical report not found"
        }

    try:
        # Update report status
        report.processing_status = "PROCESSING"
        db.commit()

        # Resolve safe path (handles both relative and absolute paths)
        resolved_path = resolve_safe_report_path(report.file_path)

        # Extract text using OCR
        extracted_text = extract_text(
            resolved_path,
            report.file_type
        )

        if not extracted_text.strip():
            report.processing_status = "NEEDS_REVIEW"
            extraction_status = "NEEDS_REVIEW"
            message = "No readable text could be extracted. Manual review is required."
        else:
            report.processing_status = "NEEDS_REVIEW"
            extraction_status = "NEEDS_REVIEW"
            message = "Report processed successfully and is ready for review."

        # Upsert extracted text in database (report_id is UNIQUE)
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
            "processing_status": report.processing_status,
            "message": message
        }

    except Exception as exc:
        db.rollback()
        logger.exception("OCR processing failed for report_id=%s", report_id)
        try:
            report = db.query(MedicalReport).filter(
                MedicalReport.report_id == report_id
            ).first()
            if report:
                report.processing_status = "FAILED"
                extraction = db.query(ReportExtraction).filter(
                    ReportExtraction.report_id == report_id
                ).first()
                if extraction:
                    extraction.extraction_status = "FAILED"
                else:
                    db.add(ReportExtraction(
                        report_id=report_id,
                        extracted_text=None,
                        extraction_engine="PyMuPDF + EasyOCR",
                        extraction_status="FAILED"
                    ))
                db.commit()
        except Exception:
            db.rollback()

        return {
            "status": "error",
            "error_code": "ocr_failed",
            "message": f"OCR processing failed: {type(exc).__name__}"
        }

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
