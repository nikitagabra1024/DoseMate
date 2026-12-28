import os
import fitz

# Lazy-loaded EasyOCR reader so FastAPI starts up immediately
_reader = None


def _get_reader():
    global _reader
    if _reader is None:
        import easyocr
        _reader = easyocr.Reader(['en'], gpu=False)
    return _reader


def _extract_page_lines_grouped(page):
    """Group PDF words by vertical row (y-coordinate) so table rows stay on one line."""
    words = page.get_text("words")  # (x0, y0, x1, y1, word, block, line, word_no)
    if not words:
        return ""

    # Sort top-to-bottom then left-to-right
    words_sorted = sorted(words, key=lambda w: (round(w[1] / 5) * 5, w[0]))

    rows = []
    current_row = []
    current_y = None

    for w in words_sorted:
        y_mid = (w[1] + w[3]) / 2.0
        if current_y is None or abs(y_mid - current_y) <= 5.0:
            current_row.append(w)
            current_y = y_mid if current_y is None else (current_y * 0.7 + y_mid * 0.3)
        else:
            current_row.sort(key=lambda item: item[0])
            rows.append(" ".join(item[4] for item in current_row))
            current_row = [w]
            current_y = y_mid

    if current_row:
        current_row.sort(key=lambda item: item[0])
        rows.append(" ".join(item[4] for item in current_row))

    return "\n".join(rows)


def extract_text_from_pdf(file_path: str):
    extracted_text = []
    pdf_document = fitz.open(file_path)

    try:
        for page_number, page in enumerate(pdf_document):
            # Reconstruct horizontal table rows so lab results & prescriptions stay intact
            page_text = _extract_page_lines_grouped(page)

            if page_text.strip():
                extracted_text.append(page_text)
            else:
                # If PDF is scanned, convert page into an image and run EasyOCR
                pix = page.get_pixmap(dpi=200)
                image_path = f"{file_path}_page_{page_number}.png"
                pix.save(image_path)
                try:
                    results = _get_reader().readtext(image_path, detail=0)
                    extracted_text.append("\n".join(results))
                finally:
                    if os.path.exists(image_path):
                        os.remove(image_path)
    finally:
        pdf_document.close()

    return "\n".join(extracted_text)


def extract_text_from_image(file_path: str):
    results = _get_reader().readtext(file_path, detail=0)
    return "\n".join(results)


def extract_text(file_path: str, file_type: str):
    if file_type == "PDF":
        return extract_text_from_pdf(file_path)
    elif file_type in ["JPG", "JPEG", "PNG"]:
        return extract_text_from_image(file_path)
    else:
        raise ValueError("Unsupported file type")
