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


bp = Blueprint("company", __name__)


@bp.put('/api/organization')
@roles_required('MANAGER')
def update_organization():
    data = request.get_json(silent=True) or {}
    organization = db.session.get(Organization, org_id())
    name = (data.get("name") or "").strip()
    if not name or len(name) > 160:
        return json_error("Organization name is required.")
    organization.name = name
    organization.address = (data.get("address") or "").strip() or None
    organization.phone = (data.get("phone") or "").strip() or None
    db.session.commit()
    return jsonify({"ok": True, "message": "Organization details updated."})


@bp.post('/api/finance-manager')
@roles_required('MANAGER')
def create_or_replace_finance():
    data = request.get_json(silent=True) or {}
    name = (data.get("full_name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    employee_code = (data.get("employee_code") or "").strip()
    password = data.get("password") or ""
    if not name or not valid_email(email) or not employee_code:
        return json_error("Name, valid email and employee ID are required.")
    if len(password) < 10:
        return json_error("Temporary password must contain at least 10 characters.")
    existing = User.query.filter_by(organization_id=org_id(), role="FINANCE", active=True).first()
    if existing:
        existing.active = False
    if User.query.filter_by(email=email).first():
        return json_error("That email is already registered. Use a unique email address.", 409)
    if User.query.filter_by(organization_id=org_id(), employee_code=employee_code).first():
        return json_error("That employee ID already exists in this organization.", 409)
    finance = User(
        organization_id=org_id(), full_name=name, email=email, employee_code=employee_code,
        password_hash=generate_password_hash(password), role="FINANCE", active=True
    )
    db.session.add(finance)
    db.session.commit()
    return jsonify({"ok": True, "message": "Finance Manager account created. The previous Finance Manager, if any, is deactivated.",
                    "finance_manager": user_dict(finance)}), 201


@bp.get('/api/finance-manager')
@roles_required('MANAGER')
def get_finance_manager():
    finance = User.query.filter_by(organization_id=org_id(), role="FINANCE", active=True).first()
    return jsonify({"ok": True, "finance_manager": user_dict(finance) if finance else None})


@bp.put('/api/finance-manager')
@roles_required('MANAGER')
def update_finance_manager():
    finance = User.query.filter_by(organization_id=org_id(), role="FINANCE", active=True).first()
    if not finance:
        return json_error("No active Finance Manager is configured.", 404)
    data = request.get_json(silent=True) or {}
    name = (data.get("full_name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    employee_code = (data.get("employee_code") or "").strip()
    if not name or not valid_email(email) or not employee_code:
        return json_error("Name, valid email and employee ID are required.")
    conflict = User.query.filter(User.email == email, User.id != finance.id).first()
    if conflict:
        return json_error("That email is already registered.", 409)
    code_conflict = User.query.filter(User.organization_id == org_id(), User.employee_code == employee_code, User.id != finance.id).first()
    if code_conflict:
        return json_error("That employee ID is already in use in this organization.", 409)
    finance.full_name = name
    finance.email = email
    finance.employee_code = employee_code
    new_password = data.get("password") or ""
    if new_password:
        if len(new_password) < 10:
            return json_error("New password must contain at least 10 characters.")
        finance.password_hash = generate_password_hash(new_password)
    db.session.commit()
    return jsonify({"ok": True, "message": "Finance Manager details updated.", "finance_manager": user_dict(finance)})
