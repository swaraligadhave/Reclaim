# Reclaim-Sem1-Project-IMCC
# ReClaim MultiOrg

A full-stack, multi-organization employee reimbursement management application built with Flask, Flask-SQLAlchemy, MySQL, HTML, CSS, JavaScript and Bootstrap.

This project has been reorganized from the supplied ReClaim source into separate Flask Blueprints and frontend asset files. Existing API paths and the supplied frontend behavior are retained.

## Existing workflows

- Organization Manager registers an organization and their Manager account.
- Manager creates or replaces the organization's active Finance Manager.
- Manager adds employees individually or imports employees using CSV.
- Employees sign in after their accounts are created by the Manager.
- Employees submit reimbursement claims with a PDF/JPG/JPEG/PNG bill.
- Manager sees the configured policy limit and excess amount; employees do not receive those internal fields.
- Manager approves, rejects or returns claims.
- Finance sees manager-approved claims and records a payment reference to mark claims reimbursed.
- Employee accounts can be deactivated/reactivated, preserving claim history.
- Business records are scoped by organization ID.

## Project structure

```text
ReClaim_MultiOrg/
├── app.py                  # Flask app factory and Blueprint registration
├── config.py               # Environment-based configuration
├── constants.py            # Claim statuses and allowed file extensions
├── extensions.py           # Shared SQLAlchemy extension
├── requirements.txt
├── .env.example
├── .gitignore
├── employee_import_template.csv
├── auth/routes.py          # Register, login, logout, current-user API
├── company/routes.py       # Organization and Finance Manager management
├── employee/routes.py      # Employee CRUD and CSV import
├── manager/routes.py       # Expense policies and manager claim decisions
├── claims/routes.py        # Claim submission, listing, bill access, dashboard
├── finance/routes.py       # Finance payment processing
├── main/routes.py          # Home page and health check
├── database/
│   ├── models.py           # SQLAlchemy models
│   ├── connection.py       # Database connectivity helper
│   └── schema.sql          # Database creation SQL
├── utils/helpers.py        # Shared auth, validation and serialization helpers
├── templates/index.html
├── static/css/style.css
├── static/js/app.js
├── uploads/                # Runtime invoice storage; ignored by Git
└── tests/                  # Reserved for automated tests
```

## Requirements

- Python 3.10 or newer
- MySQL Server 8.x (or compatible MySQL version)
- VS Code (recommended)

## 1. Create the database

Start MySQL and run the following in MySQL Workbench or the MySQL command line:

```sql
CREATE DATABASE IF NOT EXISTS reclaim_db
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

You can also run `database/schema.sql`.

## 2. Open the project and create a virtual environment

In VS Code, open the `ReClaim_MultiOrg` folder.

Windows PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, use Command Prompt:

```bat
.venv\Scripts\activate.bat
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

## 3. Configure environment variables

Copy `.env.example` to a new file named `.env` in the project root.

Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Then edit `.env`:

```env
SECRET_KEY=put-a-long-random-secret-here
DATABASE_URL=mysql+pymysql://root:MyPassword@localhost:3306/reclaim_db?charset=utf8mb4
UPLOAD_FOLDER=uploads
MAX_CONTENT_LENGTH_MB=10
```

Replace `MyPassword` with your actual MySQL password. Do not commit `.env` or share it. If the password contains URL-reserved characters such as `@`, `#`, `/`, `:` or `%`, URL-encode those characters in the connection URL.

## 4. Create the database tables

With the virtual environment activated and `.env` configured:

```bash
flask --app app init-db
```

Expected output:

```text
ReClaim database tables created. No demo data was inserted.
```

This creates empty tables. It does not insert demo users or claims.

## 5. Run ReClaim

```bash
flask --app app run --debug
```

Alternatively:

```bash
python app.py
```

Open:

```text
http://127.0.0.1:5000
```

Keep the terminal open while using the application. Press `Ctrl+C` to stop the server.

## 6. First-time application setup

1. Open the application and select **Register organization**.
2. Register the organization and the first Manager account.
3. Sign in as the Manager.
4. Configure the Finance Manager account.
5. Add employees individually or import the provided CSV template.
6. Configure expense policies.
7. Employees can then sign in and submit claims.

The employee CSV must use these column names:

```csv
employee_id,full_name,email,department,initial_password
```

Initial passwords must contain at least 10 characters. The backend hashes passwords before storing them. Handle the CSV securely because it contains initial passwords.

## 7. GitHub: what to commit and what not to commit

<!-- Commit:
- Python source files
- HTML, CSS and JavaScript
- `requirements.txt`
- `database/schema.sql`
- `.env.example`
- `README.md`
- `employee_import_template.csv`



The supplied `.gitignore` excludes these items.

## Notes about this reorganization

- The original API URL paths are retained through Flask Blueprints. -->
