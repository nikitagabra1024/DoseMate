
import os
import fitz
import easyocr
from PIL import Image


# Initialize EasyOCR reader
# English language for now
reader = easyocr.Reader(['en'], gpu=False)


def extract_text_from_pdf(file_path: str):

    extracted_text = []

    pdf_document = fitz.open(file_path)

    for page_number, page in enumerate(pdf_document):

        # First try extracting embedded PDF text
        page_text = page.get_text("text")

        if page_text.strip():
            extracted_text.append(page_text)

        else:
            # If PDF is scanned, convert page into an image
            pix = page.get_pixmap(dpi=200)

            image_path = f"{file_path}_page_{page_number}.png"

            pix.save(image_path)

            # Use EasyOCR on the image
            results = reader.readtext(image_path, detail=0)

            extracted_text.append("\n".join(results))

            os.remove(image_path)

    pdf_document.close()

    return "\n".join(extracted_text)


def extract_text_from_image(file_path: str):

    results = reader.readtext(file_path, detail=0)

    return "\n".join(results)


def extract_text(file_path: str, file_type: str):

    if file_type == "PDF":
        return extract_text_from_pdf(file_path)

    elif file_type in ["JPG", "JPEG", "PNG"]:
        return extract_text_from_image(file_path)

    else:
        raise ValueError("Unsupported file type")
