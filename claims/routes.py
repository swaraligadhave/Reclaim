
import secrets
from datetime import date
from pathlib import Path

from flask import Blueprint, current_app, jsonify, request
from flask import send_from_directory
from werkzeug.utils import secure_filename

from constants import CLAIM_STATUSES
from database.models import (
    Claim,
    ExpensePolicy,
    normalize_claim_type
)
from extensions import db

from ocr.extractor import extract_invoice_details

from utils.helpers import (
    allowed_file,
    claim_dict,
    current_user,
    json_error,
    login_required,
    money,
    org_id,
    roles_required
)


bp = Blueprint("claims", __name__)


# ==========================================
# EMPLOYEE: SUBMIT CLAIM
# ==========================================

@bp.post("/api/claims")
@roles_required("EMPLOYEE")
def submit_claim():

    # --------------------------------------
    # 1. GET AND VALIDATE FORM DETAILS
    # --------------------------------------

    raw_claim_type = request.form.get("claim_type") or ""
    claim_type = normalize_claim_type(raw_claim_type)

    if not claim_type:
        return json_error("Please select a valid expense category.")

    expense_date = (request.form.get("expense_date") or "").strip()
    description = (request.form.get("description") or "").strip()
    bill = request.files.get("bill")

    # --------------------------------------
    # 2. VALIDATE CLAIM AMOUNT
    # --------------------------------------

    try:
        amount = float(request.form.get("amount", ""))

    except (TypeError, ValueError):
        return json_error("Enter a valid claim amount.")

    if amount <= 0:
        return json_error("Claim amount must be greater than zero.")

    # --------------------------------------
    # 3. VALIDATE OTHER CLAIM DETAILS
    # --------------------------------------

    if not description or len(description) < 5:
        return json_error(
            "A description of at least 5 characters is required."
        )

    try:
        parsed_date = date.fromisoformat(expense_date)

        if parsed_date > date.today():
            return json_error("Expense date cannot be in the future.")

    except (ValueError, TypeError):
        return json_error("Enter a valid expense date.")

    # --------------------------------------
    # 4. VALIDATE BILL
    # --------------------------------------

    if not bill or not bill.filename or not allowed_file(bill.filename):
        return json_error("Upload a PDF, JPG, JPEG or PNG bill.")

    original = secure_filename(bill.filename)

    if not original:
        return json_error("Invalid bill filename.")

    storage_name = (
        secrets.token_hex(16) +
        Path(original).suffix.lower()
    )

    upload_path = (
        Path(current_app.config["UPLOAD_FOLDER"]) /
        storage_name
    )

    # --------------------------------------
    # 5. SAVE ORIGINAL BILL
    # --------------------------------------

    try:
        bill.save(str(upload_path))

    except Exception:
        return json_error("Unable to save the uploaded bill.")

    # --------------------------------------
    # 6. RUN OCR ON UPLOADED BILL
    # --------------------------------------

    ocr_status = "FAILED"

    ocr_vendor_name = None
    ocr_invoice_number = None
    ocr_invoice_date = None
    ocr_gstin = None
    ocr_total_amount = None

    try:
        ocr_result = extract_invoice_details(str(upload_path))

        ocr_status = ocr_result.get("status", "FAILED")

        details = ocr_result.get("details") or {}

        ocr_vendor_name = details.get("vendor_name")
        ocr_invoice_number = details.get("invoice_number")
        ocr_invoice_date = details.get("invoice_date")
        ocr_gstin = details.get("gstin")

        extracted_amount = details.get("total_amount")

        if extracted_amount is not None:
            try:
                extracted_amount = float(extracted_amount)

                if extracted_amount > 0:
                    ocr_total_amount = extracted_amount

            except (TypeError, ValueError):
                ocr_total_amount = None

        # Do not label OCR as completed
        # if the bill total could not be extracted.
        if ocr_total_amount is None and ocr_status == "COMPLETED":
            ocr_status = "PARTIAL"

    except Exception:
        current_app.logger.exception(
            "OCR processing failed for claim bill: %s",
            storage_name
        )

        ocr_status = "FAILED"

    # --------------------------------------
    # 7. GET COMPANY EXPENSE POLICY
    # --------------------------------------

    policy = ExpensePolicy.query.filter_by(
        organization_id=org_id(),
        claim_type=claim_type
    ).first()

    limit = float(policy.limit_amount) if policy else None

    # --------------------------------------
    # 8. CALCULATE POLICY EXCESS
    # --------------------------------------

    # Use OCR bill total when available.
    # Otherwise use employee-entered amount
    # as a provisional value for manual review.

    amount_for_policy_check = (
        ocr_total_amount
        if ocr_total_amount is not None
        else amount
    )

    excess = (
        max(0, amount_for_policy_check - limit)
        if limit is not None
        else None
    )

    # --------------------------------------
    # 9. CREATE CLAIM RECORD
    # --------------------------------------

    claim = Claim(
        organization_id=org_id(),
        employee_id=current_user().id,

        # Standardized expense category.
        claim_type=claim_type,

        expense_date=parsed_date,
        amount=amount,
        description=description,

        bill_filename=original,
        bill_storage_name=storage_name,

        # OCR extracted information.
        ocr_vendor_name=ocr_vendor_name,
        ocr_invoice_number=ocr_invoice_number,
        ocr_invoice_date=ocr_invoice_date,
        ocr_gstin=ocr_gstin,
        ocr_total_amount=ocr_total_amount,
        ocr_status=ocr_status,

        # Internal company policy information.
        policy_limit=limit,
        excess_amount=excess,

        status="SUBMITTED"
    )

    # --------------------------------------
    # 10. SAVE CLAIM IN DATABASE
    # --------------------------------------

    try:
        db.session.add(claim)
        db.session.commit()

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            "Unable to save reimbursement claim."
        )

        return json_error(
            "Unable to submit claim. Please try again.",
            500
        )

    # --------------------------------------
    # 11. RETURN EMPLOYEE RESPONSE
    # --------------------------------------

    # Internal OCR and policy information
    # is not included in the employee response.

    return jsonify({
        "ok": True,
        "message": "Claim submitted successfully.",
        "claim": claim_dict(
            claim,
            include_internal=False
        )
    }), 201


# ==========================================
# LIST CLAIMS
# ==========================================

@bp.get("/api/claims")
@login_required
def list_claims():

    user = current_user()

    query = Claim.query.filter_by(
        organization_id=user.organization_id
    )

    # Employee sees only their own claims.
    if user.role == "EMPLOYEE":

        query = query.filter_by(
            employee_id=user.id
        )

    # Manager sees claims belonging to the organization.
    elif user.role == "MANAGER":

        pass

    # Finance sees only manager-approved claims.
    elif user.role == "FINANCE":

        query = query.filter(
            Claim.status.in_([
                "APPROVED",
                "UNDER_FINANCE_REVIEW",
                "REIMBURSED"
            ])
        )

    claims = query.order_by(
        Claim.created_at.desc()
    ).all()

    claim_rows = []

    for claim in claims:

        row = claim_dict(
            claim,
            include_internal=(user.role == "MANAGER")
        )

        # Finance sees the approved amount,
        # not the original employee-entered amount.
        if user.role == "FINANCE":

            row["claimed_amount"] = money(claim.amount)

            row["amount"] = money(
                claim.approved_amount
                if claim.approved_amount is not None
                else claim.amount
            )

            row["approved_amount"] = money(claim.approved_amount)

        claim_rows.append(row)

    return jsonify({
        "ok": True,
        "claims": claim_rows
    })


# ==========================================
# VIEW ORIGINAL UPLOADED BILL
# ==========================================

@bp.get("/api/claims/<int:claim_id>/bill")
@login_required
def get_claim_bill(claim_id):

    user = current_user()

    claim = Claim.query.filter_by(
        id=claim_id,
        organization_id=user.organization_id
    ).first()

    if not claim:
        return json_error("Claim not found.", 404)

    # Employee can access only their own bill.
    if user.role == "EMPLOYEE" and claim.employee_id != user.id:

        return json_error(
            "You cannot access this bill.",
            403
        )

    # Finance can access only manager-approved claims.
    if (
        user.role == "FINANCE"
        and claim.status not in {
            "APPROVED",
            "UNDER_FINANCE_REVIEW",
            "REIMBURSED"
        }
    ):

        return json_error(
            "This claim has not been approved by the manager.",
            403
        )

    return send_from_directory(
        current_app.config["UPLOAD_FOLDER"],
        claim.bill_storage_name,
        as_attachment=False,
        download_name=claim.bill_filename
    )


# ==========================================
# DASHBOARD STATISTICS
# ==========================================

@bp.get("/api/dashboard")
@login_required
def dashboard():

    user = current_user()

    base = Claim.query.filter_by(
        organization_id=user.organization_id
    )

    if user.role == "EMPLOYEE":

        base = base.filter_by(
            employee_id=user.id
        )

    elif user.role == "FINANCE":

        base = base.filter(
            Claim.status.in_([
                "APPROVED",
                "UNDER_FINANCE_REVIEW",
                "REIMBURSED"
            ])
        )

    claims = base.all()

    counts = {}

    for status in CLAIM_STATUSES:

        counts[status] = sum(
            1 for claim in claims
            if claim.status == status
        )

    return jsonify({
        "ok": True,
        "counts": counts,
        "total_claims": len(claims)
    })
