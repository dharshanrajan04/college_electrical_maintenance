from flask import Flask, render_template, session
from flask_wtf.csrf import CSRFProtect, CSRFError
from config import Config
from database import init_db, close_db
from models.auth import get_current_user
from models.notifications import get_unread_count
from routes.auth_routes import auth_bp
from routes.admin_routes import admin_bp
from routes.complaint_routes import complaint_bp
from routes.electrician_routes import electrician_bp


csrf = CSRFProtect()


def create_app() -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)

    csrf.init_app(app)
    app.teardown_appcontext(close_db)

    # Initialize SQLite database & seed college structure idempotently
    init_db(app.config["DATABASE_PATH"])

    # Register blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(complaint_bp)
    app.register_blueprint(electrician_bp)

    @app.context_processor
    def inject_global_context():
        role = session.get("user_role")
        user_id = session.get("user_id")
        unread_count = 0
        current_user = None
        if role in ("admin", "electrician") and user_id:
            current_user = get_current_user()
            unread_count = get_unread_count(role, user_id)
        return {
            "app_name": app.config["APP_NAME"],
            "college_name": app.config["COLLEGE_NAME"],
            "user_role": role,
            "current_user": current_user,
            "unread_notifications_count": unread_count,
        }

    @app.errorhandler(403)
    def forbidden(_err):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(_err):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def server_error(_err):
        return render_template("errors/500.html"), 500

    @app.errorhandler(CSRFError)
    def handle_csrf_error(err):
        return render_template("errors/403.html", reason=f"Security token expired or invalid: {err.description}"), 400

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
