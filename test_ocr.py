
from ocr.extractor import extract_invoice_details

file_path = "uploads/test_bill.png"

result = extract_invoice_details(file_path)

print("\n========== OCR RESULT ==========")
print("Status:", result["status"])

print("\nExtracted Details:")
for key, value in result["details"].items():
    print(f"{key}: {value}")

print("\nError:", result.get("error", "No error"))

print("\nRaw OCR Text:")
print(result.get("raw_text", "No text extracted"))

print("================================")
