import os
import cv2
import numpy as np
import fitz

# Lazy-loaded EasyOCR reader so FastAPI starts up immediately
_reader = None


def _get_reader():
    global _reader
    if _reader is None:
        import easyocr
        _reader = easyocr.Reader(['en'], gpu=False)
    return _reader


def warmup_reader():
    """Pre-load EasyOCR model in a background thread so the first image upload isn't delayed."""
    try:
        _get_reader()
        print("[DoseMate OCR] EasyOCR reader warmed up and ready.")
    except Exception as exc:
        print(f"[DoseMate OCR] Warmup skipped: {exc}")


def _extract_page_lines_grouped(page):
    """Group PDF words by vertical row (y-coordinate) so table rows stay on one line."""
    words = page.get_text("words")  # (x0, y0, x1, y1, word, block, line, word_no)
    if not words:
        return ""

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


def _resize_for_ocr(img: np.ndarray, max_dim: int = 1280) -> np.ndarray:
    """Keep image dimensions bounded so EasyOCR CPU inference stays fast & low-RAM."""
    h, w = img.shape[:2]
    longest = max(h, w)
    if longest > max_dim:
        scale = max_dim / float(longest)
        img = cv2.resize(img, (max(1, int(w * scale)), max(1, int(h * scale))), interpolation=cv2.INTER_AREA)
    return img


def _preprocess_image_for_ocr(file_path: str):
    """Load, measure blur (Laplacian variance), resize safely, and gently enhance dim/blurry photos."""
    img = cv2.imread(file_path)
    if img is None:
        raise ValueError(f"Could not read image file: {file_path}")

    img = _resize_for_ocr(img, max_dim=1280)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Measure original sharpness before any enhancement (clear docs ~900-1800; soft/mildly blurry ~150-450; very blurry <150)
    sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    is_blurry = sharpness < 450.0

    if is_blurry:
        # Boost local contrast & gently sharpen blurry/dim phone photos without inventing characters
        clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8))
        enhanced = clahe.apply(gray)
        blur_base = cv2.GaussianBlur(enhanced, (0, 0), 1.4)
        processed = cv2.addWeighted(enhanced, 1.55, blur_base, -0.55, 0)
    else:
        # Clean/sharp screenshot — light contrast polish only
        processed = gray

    return processed, sharpness, is_blurry


def _group_easyocr_rows(detections):
    """Group EasyOCR (bbox, text, conf) items into horizontal rows so table columns stay aligned."""
    if not detections:
        return "", None

    items = []
    confs = []
    for bbox, text, conf in detections:
        txt = (text or "").strip()
        if not txt:
            continue
        xs = [p[0] for p in bbox]
        ys = [p[1] for p in bbox]
        x_min = min(xs)
        y_mid = (min(ys) + max(ys)) / 2.0
        height = max(1.0, max(ys) - min(ys))
        items.append((y_mid, x_min, height, txt))
        if conf is not None:
            confs.append(float(conf))

    if not items:
        return "", None

    items.sort(key=lambda it: (it[0], it[1]))
    median_h = float(np.median([it[2] for it in items]))
    row_tol = max(8.0, median_h * 0.6)

    rows = []
    current_row = []
    current_y = None

    for y_mid, x_min, height, txt in items:
        if current_y is None or abs(y_mid - current_y) <= row_tol:
            current_row.append((x_min, txt))
            current_y = y_mid if current_y is None else (current_y * 0.7 + y_mid * 0.3)
        else:
            current_row.sort(key=lambda p: p[0])
            rows.append(" ".join(p[1] for p in current_row))
            current_row = [(x_min, txt)]
            current_y = y_mid

    if current_row:
        current_row.sort(key=lambda p: p[0])
        rows.append(" ".join(p[1] for p in current_row))

    avg_conf = round((sum(confs) / len(confs)) * 100.0, 2) if confs else None
    return "\n".join(rows), avg_conf


def extract_image_with_meta(file_path: str):
    processed, sharpness, is_blurry = _preprocess_image_for_ocr(file_path)
    detections = _get_reader().readtext(
        processed,
        detail=1,
        canvas_size=1280,
        mag_ratio=1.0,
        paragraph=False,
    )
    text, avg_conf = _group_easyocr_rows(detections)

    # Safety penalty for noticeably blurry images so Human-in-the-Loop warning always triggers
    if is_blurry and avg_conf is not None:
        if sharpness < 60.0:
            avg_conf = round(min(avg_conf, 58.0), 2)
        else:
            avg_conf = round(min(avg_conf * 0.85, 72.0), 2)

    engine = "EasyOCR (Blurry Image Enhanced)" if is_blurry else "EasyOCR"
    return {
        "text": text,
        "confidence_score": avg_conf,
        "is_blurry": is_blurry,
        "sharpness": round(sharpness, 1),
        "engine": engine,
    }


def extract_text_from_pdf(file_path: str):
    return extract_pdf_with_meta(file_path)["text"]


def extract_pdf_with_meta(file_path: str):
    extracted_text = []
    confidences = []
    used_ocr = False
    any_blurry = False
    pdf_document = fitz.open(file_path)

    try:
        for page_number, page in enumerate(pdf_document):
            page_text = _extract_page_lines_grouped(page)

            if page_text.strip():
                extracted_text.append(page_text)
                confidences.append(96.0)
            else:
                used_ocr = True
                pix = page.get_pixmap(dpi=150)
                image_path = f"{file_path}_page_{page_number}.png"
                pix.save(image_path)
                try:
                    meta = extract_image_with_meta(image_path)
                    extracted_text.append(meta["text"])
                    if meta["confidence_score"] is not None:
                        confidences.append(meta["confidence_score"])
                    if meta["is_blurry"]:
                        any_blurry = True
                finally:
                    if os.path.exists(image_path):
                        os.remove(image_path)
    finally:
        pdf_document.close()

    avg_conf = round(sum(confidences) / len(confidences), 2) if confidences else None
    engine = "PyMuPDF + EasyOCR" if used_ocr else "PyMuPDF"
    return {
        "text": "\n".join(extracted_text),
        "confidence_score": avg_conf,
        "is_blurry": any_blurry,
        "sharpness": None,
        "engine": engine,
    }


def extract_text_from_image(file_path: str):
    return extract_image_with_meta(file_path)["text"]


def extract_text_with_meta(file_path: str, file_type: str):
    if file_type == "PDF":
        return extract_pdf_with_meta(file_path)
    elif file_type in ["JPG", "JPEG", "PNG"]:
        return extract_image_with_meta(file_path)
    else:
        raise ValueError("Unsupported file type")


def extract_text(file_path: str, file_type: str):
    return extract_text_with_meta(file_path, file_type)["text"]
