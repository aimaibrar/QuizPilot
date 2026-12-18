import os
from flask import Flask, render_template
from flask_login import LoginManager
from config import Config
from db import close_db, ensure_daily_backup, init_db
from models import get_user_by_id
from security import generate_csrf_token, verify_csrf_token
from timing import to_local_display


def create_app(test_config: dict | None = None) -> Flask:
    """Create and configure the QuizPilot Flask application."""
    app = Flask(__name__)
    app.config.from_object(Config)

    if test_config:
        app.config.update(test_config)

    # Ensure runtime directories and schema exist
    init_db(app.config["DATABASE_PATH"])
    app.teardown_appcontext(close_db)

    # Flask-Login setup
    login_manager = LoginManager()
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Please log in to access QuizPilot."
    login_manager.login_message_category = "info"
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id: str):
        try:
            return get_user_by_id(int(user_id))
        except (TypeError, ValueError):
            return None

    # CSRF protection and Jinja helpers
    app.jinja_env.globals["csrf_token"] = generate_csrf_token
    app.jinja_env.filters["local_dt"] = to_local_display

    @app.before_request
    def _before_request():
        verify_csrf_token()
        if not app.config.get("TESTING", False):
            ensure_daily_backup(app.config["DATABASE_PATH"], app.config["BACKUP_DIR"])

    # Register blueprints
    from blueprints.auth import auth_bp
    from blueprints.dashboard import dashboard_bp
    from blueprints.users import users_bp
    from blueprints.audit_logs import audit_bp
    from blueprints.questions import questions_bp
    from blueprints.quizzes import quizzes_bp
    from blueprints.attempts import attempts_bp
    from blueprints.results import results_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(users_bp)
    app.register_blueprint(audit_bp)
    app.register_blueprint(questions_bp)
    app.register_blueprint(quizzes_bp)
    app.register_blueprint(attempts_bp)
    app.register_blueprint(results_bp)

    # Error handlers
    @app.errorhandler(403)
    def forbidden(err):
        return render_template("errors/403.html", error=err), 403

    @app.errorhandler(404)
    def not_found(err):
        return render_template("errors/404.html", error=err), 404

    @app.errorhandler(500)
    def server_error(err):
        return render_template("errors/500.html", error=err), 500

    if not app.config.get("TESTING", False):
        from seed import seed_if_empty

        with app.app_context():
            seed_if_empty()

    return app


if __name__ == "__main__":
    application = create_app()
    from seed import seed_if_empty

    with application.app_context():
        seed_if_empty()

    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    application.run(host="0.0.0.0", port=port, debug=debug)
