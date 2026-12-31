from pathlib import Path

from flask import Flask, jsonify

from config import Config
from extensions import db


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
    db.init_app(app)

    # Import models before SQLAlchemy creates tables.
    from database import models  # noqa: F401

    from main.routes import bp as main_bp
    from auth.routes import bp as auth_bp
    from company.routes import bp as company_bp
    from employee.routes import bp as employee_bp
    from manager.routes import bp as manager_bp
    from claims.routes import bp as claims_bp
    from finance.routes import bp as finance_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(company_bp)
    app.register_blueprint(employee_bp)
    app.register_blueprint(manager_bp)
    app.register_blueprint(claims_bp)
    app.register_blueprint(finance_bp)

    @app.errorhandler(413)
    def too_large(_error):
        return jsonify({
            "ok": False,
            "message": "File is too large. Maximum upload size is 10 MB."
        }), 413

    @app.cli.command("init-db")
    def init_db():
        """Create database tables. Run: flask --app app init-db"""
        with app.app_context():
            db.create_all()
        print("ReClaim database tables created. No demo data was inserted.")

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=True)
