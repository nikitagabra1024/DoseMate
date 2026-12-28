
import os
import threading
import pymupdf


# Lazily initialized EasyOCR reader to avoid slow startup and import-time downloads
_reader = None
_reader_lock = threading.Lock()


def get_reader():
    global _reader
    if _reader is None:
        with _reader_lock:
            if _reader is None:
                import easyocr
                _reader = easyocr.Reader(['en'], gpu=False)
    return _reader


def _ensure_file_exists(file_path: str):
    if not file_path or not os.path.isfile(file_path):
        raise FileNotFoundError(f"Report file not found: {file_path}")


def extract_text_from_pdf(file_path: str):

    _ensure_file_exists(file_path)
    extracted_text = []
    pdf_document = pymupdf.open(file_path)

    try:
        for page_number, page in enumerate(pdf_document):

            # First try extracting embedded PDF text
            page_text = page.get_text("text")

            if page_text.strip():
                extracted_text.append(page_text)

            else:
                # If PDF is scanned, convert page into an image
                pix = page.get_pixmap(dpi=200)
                image_path = f"{file_path}_page_{page_number}.png"

                try:
                    pix.save(image_path)
                    # Use EasyOCR on the image
                    results = get_reader().readtext(image_path, detail=0)
                    extracted_text.append("\n".join(results))
                finally:
                    if os.path.exists(image_path):
                        os.remove(image_path)
    finally:
        pdf_document.close()

    return "\n".join(extracted_text)


def extract_text_from_image(file_path: str):

    _ensure_file_exists(file_path)
    results = get_reader().readtext(file_path, detail=0)

    return "\n".join(results)


def extract_text(file_path: str, file_type: str):

    if file_type == "PDF":
        return extract_text_from_pdf(file_path)

    elif file_type in ["JPG", "JPEG", "PNG"]:
        return extract_text_from_image(file_path)

    else:
        raise ValueError("Unsupported file type")
