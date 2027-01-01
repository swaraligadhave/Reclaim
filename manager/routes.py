
import csv
import io
import secrets
from datetime import datetime, date
from pathlib import Path

from flask import (
    Blueprint,
    current_app,
    jsonify,
    render_template,
    request,
    session,
    send_from_directory
)

from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

from constants import CLAIM_STATUSES, MANAGER_DECISIONS

from database.models import (
    Claim,
    ExpensePolicy,
    Organization,
    User,
    EXPENSE_CATEGORIES,
    normalize_claim_type
)

from extensions import db

from utils.helpers import (
    allowed_file,
    claim_dict,
    current_user,
    json_error,
    login_required,
    money,
    org_id,
    roles_required,
    user_dict,
    valid_email
)


bp = Blueprint("manager", __name__)


# ==========================================
# LIST EXPENSE POLICIES
# ==========================================

@bp.get("/api/policies")
@roles_required("MANAGER")
def list_policies():

    policies = ExpensePolicy.query.filter_by(
        organization_id=org_id()
    ).order_by(
        ExpensePolicy.claim_type
    ).all()

    # Include every standard category.
    # Categories without a saved policy show None.

    saved_policies = {
        p.claim_type: money(p.limit_amount)
        for p in policies
    }

    policy_list = []

    for category in EXPENSE_CATEGORIES:

        policy_list.append({
            "claim_type": category,
            "limit_amount": saved_policies.get(category)
        })

    return jsonify({
        "ok": True,
        "categories": EXPENSE_CATEGORIES,
        "policies": policy_list
    })


# ==========================================
# SAVE OR UPDATE EXPENSE POLICY
# ==========================================

@bp.put("/api/policies")
@roles_required("MANAGER")
def save_policy():

    data = request.get_json(silent=True) or {}

    # Standardize and validate category.
    raw_claim_type = data.get("claim_type") or ""

    claim_type = normalize_claim_type(raw_claim_type)

    if not claim_type:
        return json_error("Please select a valid expense category.")

    # Validate reimbursement limit.
    try:
        limit = float(data.get("limit_amount"))

    except (TypeError, ValueError):
        return json_error("Enter a valid policy amount.")

    if limit < 0:
        return json_error("Policy limit cannot be negative.")

    # Find existing policy for this organization and category.
    policy = ExpensePolicy.query.filter_by(
        organization_id=org_id(),
        claim_type=claim_type
    ).first()

    if policy:

        # Update existing policy.
        policy.limit_amount = limit

    else:

        # Create new policy if it does not exist.
        policy = ExpensePolicy(
            organization_id=org_id(),
            claim_type=claim_type,
            limit_amount=limit
        )

        db.session.add(policy)

    try:
        db.session.commit()

    except Exception:

        db.session.rollback()

        current_app.logger.exception(
            "Unable to save expense policy."
        )

        return json_error(
            "Unable to save policy. Please try again.",
            500
        )

    return jsonify({
        "ok": True,
        "message": f"{claim_type} reimbursement limit saved successfully.",
        "policy": {
            "claim_type": claim_type,
            "limit_amount": money(policy.limit_amount)
        }
    })


# ==========================================
# MANAGER: APPROVE / REJECT / RETURN CLAIM
# ==========================================

@bp.post("/api/claims/<int:claim_id>/manager-decision")
@roles_required("MANAGER")
def manager_decision(claim_id):

    claim = Claim.query.filter_by(
        id=claim_id,
        organization_id=org_id()
    ).first()

    if not claim:
        return json_error("Claim not found.", 404)

    if claim.status not in {"SUBMITTED", "RETURNED"}:
        return json_error(
            "This claim is not awaiting manager review."
        )

    data = request.get_json(silent=True) or {}

    decision = (data.get("decision") or "").upper()

    note = (data.get("note") or "").strip()

    if decision not in MANAGER_DECISIONS:
        return json_error(
            "Choose approve, reject or return."
        )

    # A reason is required for rejection or return.
    if decision in {"REJECTED", "RETURNED"} and len(note) < 3:

        return json_error(
            "Add a reason or correction note."
        )

    # --------------------------------------
    # APPROVE CLAIM
    # --------------------------------------

    if decision == "APPROVED":

        try:
            approved = float(
                data.get("approved_amount", claim.amount)
            )

        except (TypeError, ValueError):

            return json_error(
                "Enter a valid approved amount."
            )

        if approved <= 0 or approved > float(claim.amount):

            return json_error(
                "Approved amount must be greater than zero and cannot exceed the claimed amount."
            )

        claim.approved_amount = approved

    else:

        claim.approved_amount = None

    # --------------------------------------
    # SAVE MANAGER DECISION
    # --------------------------------------

    claim.status = decision

    claim.manager_note = note or None

    try:
        db.session.commit()

    except Exception:

        db.session.rollback()

        current_app.logger.exception(
            "Unable to save manager claim decision."
        )

        return json_error(
            "Unable to save your decision. Please try again.",
            500
        )

    return jsonify({
        "ok": True,
        "message": f"Claim {decision.lower()} successfully."
    })
