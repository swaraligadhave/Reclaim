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


bp = Blueprint("auth", __name__)


@bp.post('/api/register')
def register():
    data = request.get_json(silent=True) or {}
    org_name = (data.get("organization_name") or "").strip()
    manager_name = (data.get("manager_name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    address = (data.get("address") or "").strip()
    phone = (data.get("phone") or "").strip()

    if not org_name or len(org_name) > 160:
        return json_error("Enter a valid organization name (maximum 160 characters).")
    if not manager_name or len(manager_name) > 120:
        return json_error("Enter the manager's full name.")
    if not valid_email(email):
        return json_error("Enter a valid official email address.")
    if len(password) < 10:
        return json_error("Password must contain at least 10 characters.")
    if User.query.filter_by(email=email).first():
        # Email may exist in another organization, so do not expose cross-org account details.
        return json_error("This email is already registered. Please log in or use another email.", 409)

    code = "ORG-" + secrets.token_hex(4).upper()
    organization = Organization(
        organization_code=code, name=org_name, address=address or None, phone=phone or None
    )
    db.session.add(organization)
    db.session.flush()
    manager = User(
        organization_id=organization.id, full_name=manager_name, email=email,
        password_hash=generate_password_hash(password), role="MANAGER", active=True
    )
    db.session.add(manager)
    db.session.commit()
    session["user_id"] = manager.id
    return jsonify({"ok": True, "message": "Organization registered successfully.",
                    "user": user_dict(manager), "organization": {
                        "id": organization.id, "name": organization.name,
                        "organization_code": organization.organization_code
                    }}), 201


@bp.post('/api/login')
def login():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    if not valid_email(email) or not password:
        return json_error("Enter your email and password.")
    # Emails are globally unique in this implementation to make login unambiguous.
    user = User.query.filter_by(email=email, active=True).first()
    if not user or not check_password_hash(user.password_hash, password):
        return json_error("Invalid email or password.", 401)
    session.clear()
    session["user_id"] = user.id
    return jsonify({"ok": True, "user": user_dict(user)})


@bp.post('/api/logout')
@login_required
def logout():
    session.clear()
    return jsonify({"ok": True})


@bp.get('/api/me')
@login_required
def me():
    user = current_user()
    organization = db.session.get(Organization, user.organization_id)
    return jsonify({"ok": True, "user": user_dict(user), "organization": {
        "id": organization.id, "name": organization.name,
        "organization_code": organization.organization_code,
        "address": organization.address, "phone": organization.phone
    }})
