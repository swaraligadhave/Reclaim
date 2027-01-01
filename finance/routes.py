import csv
import io
import secrets
from datetime import datetime, date
from pathlib import Path

from flask import Blueprint, current_app, jsonify, render_template, request, session, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

from constants import CLAIM_STATUSES, MANAGER_DECISIONS
from database.models import Claim, ExpensePolicy, Organization, User
from extensions import db
from utils.helpers import (
    allowed_file, claim_dict, current_user, json_error, login_required,
    money, org_id, roles_required, user_dict, valid_email
)


bp = Blueprint("finance", __name__)


@bp.post('/api/claims/<int:claim_id>/finance-payment')
@roles_required('FINANCE')
def finance_payment(claim_id):
    claim = Claim.query.filter_by(id=claim_id, organization_id=org_id()).first()
    if not claim:
        return json_error("Claim not found.", 404)
    if claim.status != "APPROVED":
        return json_error("Only manager-approved claims can be reimbursed.")
    data = request.get_json(silent=True) or {}
    reference = (data.get("payment_reference") or "").strip()
    if not reference:
        return json_error("Enter the payment reference or transaction ID.")
    claim.payment_reference = reference
    claim.status = "REIMBURSED"
    claim.paid_at = datetime.utcnow()
    db.session.commit()
    return jsonify({"ok": True, "message": "Reimbursement marked as paid."})
