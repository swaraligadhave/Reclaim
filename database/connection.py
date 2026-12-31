from sqlalchemy import text

from extensions import db


def check_database_connection():
    """Return True when the configured database can execute a simple query."""
    db.session.execute(text("SELECT 1"))
    return True
