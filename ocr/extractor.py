
import re
from pathlib import Path

import cv2
import numpy as np
import pytesseract
import pymupdf

from PIL import Image


# =========================================
# 1. TESSERACT CONFIGURATION
# =========================================

pytesseract.pytesseract.tesseract_cmd = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)


# =========================================
# 2. IMAGE PREPROCESSING
# =========================================

def preprocess_image(image):
    """Improve image quality before OCR."""

    image = np.array(image.convert("RGB"))

    gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)

    height, width = gray.shape

    if width < 1800:
        scale = 1800 / width
        gray = cv2.resize(
            gray,
            None,
            fx=scale,
            fy=scale,
            interpolation=cv2.INTER_CUBIC
        )

    gray = cv2.GaussianBlur(gray, (3, 3), 0)

    processed = cv2.adaptiveThreshold(
        gray,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        31,
        11
    )

    return processed


# =========================================
# 3. IMAGE OCR
# =========================================

def extract_text_from_image(image):
    """Extract text using multiple OCR modes."""

    processed = preprocess_image(image)

    results = []

    for psm in [6, 11, 4]:
        text = pytesseract.image_to_string(
            processed,
            config=f"--oem 3 --psm {psm}"
        )

        if text.strip():
            results.append(text)

    return "\n".join(results)


# =========================================
# 4. PDF OCR
# =========================================

def extract_text_from_pdf(file_path):
    """Extract text from digital and scanned PDFs."""

    all_text = []

    pdf = pymupdf.open(file_path)

    try:
        for page in pdf:

            page_text = page.get_text().strip()

            # Render page for OCR as well.
            pix = page.get_pixmap(
                matrix=pymupdf.Matrix(3, 3),
                alpha=False
            )

            image = Image.frombytes(
                "RGB",
                [pix.width, pix.height],
                pix.samples
            )

            image_text = extract_text_from_image(image)

            if page_text:
                all_text.append(page_text)

            if image_text:
                all_text.append(image_text)

    finally:
        pdf.close()

    return "\n".join(all_text)


# =========================================
# 5. TEXT CLEANING
# =========================================

def clean_text(text):
    """Normalize OCR text."""

    text = text.replace("\x0c", " ")
    text = text.replace("|", "I")

    text = re.sub(r"[ \t]+", " ", text)

    return text.strip()


# =========================================
# 6. VENDOR EXTRACTION
# =========================================

def extract_vendor(lines):

    ignored_words = re.compile(
        r"GSTIN|GST|INVOICE|BILL|RECEIPT|"
        r"DATE|PHONE|MOBILE|ADDRESS|"
        r"AMOUNT|TOTAL|CUSTOMER|CASHIER",
        re.IGNORECASE
    )

    for line in lines[:10]:

        line = line.strip()

        if len(line) < 3:
            continue

        if ignored_words.search(line):
            continue

        if re.search(r"\d{5,}", line):
            continue

        return line[:200]

    return None


# =========================================
# 7. INVOICE NUMBER EXTRACTION
# =========================================

def extract_invoice_number(text):

    patterns = [
        r"(?:invoice\s*(?:no|number|#)\.?\s*[:#.-]?\s*)"
        r"([A-Z0-9][A-Z0-9/-]{1,})",

        r"(?:bill\s*(?:no|number|#)\.?\s*[:#.-]?\s*)"
        r"([A-Z0-9][A-Z0-9/-]{1,})",

        r"(?:receipt\s*(?:no|number|#)\.?\s*[:#.-]?\s*)"
        r"([A-Z0-9][A-Z0-9/-]{1,})",

        r"(?:inv\s*no\.?\s*[:#.-]?\s*)"
        r"([A-Z0-9][A-Z0-9/-]{1,})"
    ]

    for pattern in patterns:

        match = re.search(
            pattern,
            text,
            re.IGNORECASE
        )

        if match:
            value = match.group(1).strip()

            if not re.fullmatch(
                r"\d{1,2}[/-]\d{1,2}[/-]\d{2,4}",
                value
            ):
                return value[:100]

    return None


# =========================================
# 8. DATE EXTRACTION
# =========================================

def extract_invoice_date(text):

    date_pattern = (
        r"\b("
        r"\d{1,2}[/-]\d{1,2}[/-]\d{2,4}"
        r"|"
        r"\d{4}[/-]\d{1,2}[/-]\d{1,2}"
        r")\b"
    )

    date_match = re.search(
        r"(?:invoice\s*date|bill\s*date|date)"
        r"\s*[:.-]?\s*" + date_pattern,
        text,
        re.IGNORECASE
    )

    if date_match:
        return date_match.group(1)

    return None


# =========================================
# 9. GSTIN EXTRACTION
# =========================================

def extract_gstin(text):

    normalized = re.sub(
        r"[\s\-:]+",
        "",
        text.upper()
    )

    pattern = (
        r"\b"
        r"\d{2}[A-Z]{5}\d{4}[A-Z]"
        r"[0-9A-Z]Z[0-9A-Z]"
        r"\b"
    )

    match = re.search(pattern, normalized)

    if match:
        return match.group(0)

    return None


# =========================================
# 10. TOTAL AMOUNT EXTRACTION
# =========================================

def extract_total_amount(text):

    lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip()
    ]

    total_keywords = re.compile(
        r"\b("
        r"grand\s*total|"
        r"total\s*amount|"
        r"amount\s*payable|"
        r"net\s*amount|"
        r"total\s*payable|"
        r"bill\s*total|"
        r"total"
        r")\b",
        re.IGNORECASE
    )

    subtotal_pattern = re.compile(
        r"\b(sub\s*total|subtotal|taxable\s*value)\b",
        re.IGNORECASE
    )

    amount_pattern = re.compile(
        r"(?:₹|rs\.?|inr)?\s*"
        r"(\d[\d,]*(?:\.\d{1,2})?)",
        re.IGNORECASE
    )

    # First check lines containing total keywords.
    for index, line in enumerate(lines):

        if subtotal_pattern.search(line):
            continue

        if total_keywords.search(line):

            match = amount_pattern.findall(line)

            if match:
                try:
                    amount = float(
                        match[-1].replace(",", "")
                    )

                    if amount > 0:
                        return amount

                except ValueError:
                    pass

            # Sometimes OCR places the amount on the next line.
            if index + 1 < len(lines):

                next_line = lines[index + 1]

                match = amount_pattern.search(next_line)

                if match:
                    try:
                        amount = float(
                            match.group(1).replace(",", "")
                        )

                        if amount > 0:
                            return amount

                    except ValueError:
                        pass

    # Fallback: inspect lines containing currency symbols.
    currency_pattern = re.compile(
        r"(?:₹|Rs\.?|INR)\s*"
        r"(\d[\d,]*(?:\.\d{1,2})?)",
        re.IGNORECASE
    )

    amounts = []

    for line in lines:

        if subtotal_pattern.search(line):
            continue

        for match in currency_pattern.findall(line):

            try:
                amount = float(match.replace(",", ""))

                if amount > 0:
                    amounts.append(amount)

            except ValueError:
                pass

    if amounts:
        return max(amounts)

    return None


# =========================================
# 11. MAIN INVOICE EXTRACTION
# =========================================

def extract_invoice_details(file_path):

    path = Path(file_path)

    empty_details = {
        "vendor_name": None,
        "invoice_number": None,
        "invoice_date": None,
        "gstin": None,
        "total_amount": None
    }

    try:

        if not path.exists():
            raise FileNotFoundError(
                f"Bill file not found: {path}"
            )

        # IMAGE FILE
        if path.suffix.lower() in [
            ".jpg", ".jpeg", ".png"
        ]:

            image = Image.open(path).convert("RGB")

            text = extract_text_from_image(image)

        # PDF FILE
        elif path.suffix.lower() == ".pdf":

            text = extract_text_from_pdf(path)

        else:
            raise ValueError(
                "Unsupported bill format."
            )

        text = clean_text(text)

        lines = [
            line.strip()
            for line in text.splitlines()
            if line.strip()
        ]

        # Extract individual fields.
        vendor_name = extract_vendor(lines)

        invoice_number = extract_invoice_number(text)

        invoice_date = extract_invoice_date(text)

        gstin = extract_gstin(text)

        total_amount = extract_total_amount(text)

        details = {
            "vendor_name": vendor_name,
            "invoice_number": invoice_number,
            "invoice_date": invoice_date,
            "gstin": gstin,
            "total_amount": total_amount
        }

        found = sum(
            value is not None
            for value in details.values()
        )

        if found == len(details):
            status = "COMPLETED"

        elif found > 0:
            status = "PARTIAL"

        else:
            status = "FAILED"

        return {
            "status": status,
            "details": details,
            "raw_text": text
        }

    except Exception as error:

        return {
            "status": "FAILED",
            "details": empty_details,
            "raw_text": "",
            "error": str(error)
        }
