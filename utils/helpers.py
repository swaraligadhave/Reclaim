from functools import wraps

from flask import jsonify, session

from constants import ALLOWED_EXTENSIONS
from database.models import User
from extensions import db


def json_error(message, status=400):
    return jsonify({"ok": False, "message": message}), status


def current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    user = db.session.get(User, uid)
    if not user or not user.active:
        session.clear()
        return None
    return user


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user():
            return json_error("Please log in to continue.", 401)
        return fn(*args, **kwargs)
    return wrapper


def roles_required(*roles):
    def decorator(fn):
        @wraps(fn)
        @login_required
        def wrapper(*args, **kwargs):
            user = current_user()
            if user.role not in roles:
                return json_error("You do not have permission to perform this action.", 403)
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def org_id():
    user = current_user()
    return user.organization_id if user else None


def valid_email(value):
    return bool(value and len(value) <= 190 and "@" in value and "." in value.rsplit("@", 1)[-1])


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def money(value):
    return float(value) if value is not None else None


def user_dict(user):
    return {
        "id": user.id, "full_name": user.full_name, "email": user.email,
        "role": user.role, "employee_code": user.employee_code,
        "department": user.department, "active": user.active
    }



def claim_dict(claim, include_internal=False):
    employee = db.session.get(User, claim.employee_id)

    result = {
        "id": claim.id,
        "employee_name": employee.full_name if employee else "Unknown",
        "employee_code": employee.employee_code if employee else None,
        "employee_email": employee.email if employee else None,
        "department": employee.department if employee else None,
        "claim_type": claim.claim_type,
        "expense_date": claim.expense_date.isoformat(),
        "amount": money(claim.amount),
        "description": claim.description,
        "bill_filename": claim.bill_filename,
        "status": claim.status,
        "created_at": claim.created_at.isoformat(timespec="minutes")
    }

    # Internal information visible only to Manager
    if include_internal:
        result.update({
            "policy_limit": money(claim.policy_limit),
            "excess_amount": money(claim.excess_amount),
            "manager_note": claim.manager_note,
            "approved_amount": money(claim.approved_amount),
            "payment_reference": claim.payment_reference,
            "paid_at": (
                claim.paid_at.isoformat(timespec="minutes")
                if claim.paid_at else None
            ),

            # OCR information
            "ocr_vendor_name": claim.ocr_vendor_name,
            "ocr_invoice_number": claim.ocr_invoice_number,
            "ocr_invoice_date": claim.ocr_invoice_date,
            "ocr_gstin": claim.ocr_gstin,
            "ocr_total_amount": money(claim.ocr_total_amount),
            "ocr_status": claim.ocr_status
        })

    return result

