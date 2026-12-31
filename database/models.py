
from datetime import datetime

from sqlalchemy import UniqueConstraint

from extensions import db


# ==========================================
# STANDARD EXPENSE CATEGORIES
# ==========================================

EXPENSE_CATEGORIES = [
    "Travel",
    "Food",
    "Accommodation",
    "Internet",
    "Stationery",
    "Medical",
    "Fuel",
    "Other"
]


# ==========================================
# NORMALIZE EXPENSE CATEGORY
# ==========================================

def normalize_claim_type(value):

    if not value:
        return None

    cleaned = " ".join(str(value).strip().split())

    for category in EXPENSE_CATEGORIES:

        if cleaned.casefold() == category.casefold():
            return category

    return None


# ==========================================
# ORGANIZATION MODEL
# ==========================================

class Organization(db.Model):

    __tablename__ = "organizations"

    id = db.Column(db.Integer, primary_key=True)

    organization_code = db.Column(
        db.String(24),
        unique=True,
        nullable=False
    )

    name = db.Column(db.String(160), nullable=False)

    address = db.Column(db.String(255))

    phone = db.Column(db.String(30))

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )


# ==========================================
# USER MODEL
# ==========================================

class User(db.Model):

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)

    organization_id = db.Column(
        db.Integer,
        db.ForeignKey("organizations.id"),
        nullable=False,
        index=True
    )

    employee_code = db.Column(db.String(60))

    full_name = db.Column(db.String(120), nullable=False)

    email = db.Column(db.String(190), nullable=False)

    department = db.Column(db.String(100))

    password_hash = db.Column(db.String(255), nullable=False)

    role = db.Column(
        db.String(20),
        nullable=False
    )  # MANAGER / FINANCE / EMPLOYEE

    active = db.Column(
        db.Boolean,
        default=True,
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "email",
            name="uq_user_org_email"
        ),
        UniqueConstraint(
            "organization_id",
            "employee_code",
            name="uq_user_org_employee_code"
        ),
    )


# ==========================================
# EXPENSE POLICY MODEL
# ==========================================

class ExpensePolicy(db.Model):

    __tablename__ = "expense_policies"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    organization_id = db.Column(
        db.Integer,
        db.ForeignKey("organizations.id"),
        nullable=False,
        index=True
    )

    claim_type = db.Column(
        db.String(80),
        nullable=False
    )

    limit_amount = db.Column(
        db.Numeric(12, 2),
        nullable=False
    )

    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "claim_type",
            name="uq_policy_org_type"
        ),
    )


# ==========================================
# CLAIM MODEL
# ==========================================

class Claim(db.Model):

    __tablename__ = "claims"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    organization_id = db.Column(
        db.Integer,
        db.ForeignKey("organizations.id"),
        nullable=False,
        index=True
    )

    employee_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False,
        index=True
    )

    claim_type = db.Column(
        db.String(80),
        nullable=False
    )

    expense_date = db.Column(
        db.Date,
        nullable=False
    )

    amount = db.Column(
        db.Numeric(12, 2),
        nullable=False
    )

    description = db.Column(
        db.Text,
        nullable=False
    )

    bill_filename = db.Column(
        db.String(255),
        nullable=False
    )

    bill_storage_name = db.Column(
        db.String(255),
        nullable=False
    )

    # ======================================
    # OCR EXTRACTED INVOICE INFORMATION
    # ======================================

    ocr_vendor_name = db.Column(
        db.String(200)
    )

    ocr_invoice_number = db.Column(
        db.String(100)
    )

    ocr_invoice_date = db.Column(
        db.String(30)
    )

    ocr_gstin = db.Column(
        db.String(20)
    )

    ocr_total_amount = db.Column(
        db.Numeric(12, 2)
    )

    ocr_status = db.Column(
        db.String(30),
        default="PENDING",
        nullable=False
    )

    # ======================================
    # COMPANY POLICY INFORMATION
    # ======================================

    policy_limit = db.Column(
        db.Numeric(12, 2)
    )

    excess_amount = db.Column(
        db.Numeric(12, 2)
    )

    # ======================================
    # CLAIM APPROVAL INFORMATION
    # ======================================

    status = db.Column(
        db.String(32),
        default="SUBMITTED",
        nullable=False
    )

    manager_note = db.Column(
        db.String(500)
    )

    approved_amount = db.Column(
        db.Numeric(12, 2)
    )

    # ======================================
    # FINANCE PAYMENT INFORMATION
    # ======================================

    payment_reference = db.Column(
        db.String(120)
    )

    paid_at = db.Column(
        db.DateTime
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )
