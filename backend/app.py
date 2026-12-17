from flask_cors import CORS
from urllib.parse import urlsplit

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

from backend.config import Config
from backend.database import init_app as init_database


def create_app(test_config=None):
    app = Flask(__name__)

    app.config.from_object(Config)
    CORS(
    app,
    resources={
        r"/api/*": {
            "origins": list(app.config["TRUSTED_ORIGINS"])
        }
    },
    supports_credentials=True
)

    if test_config is not None:
        app.config.update(test_config)

    if not app.config.get("SECRET_KEY"):
        raise RuntimeError(
            "SECRET_KEY is missing. Configure backend/.env."
        )

    init_database(app)

    @app.before_request
    def validate_api_origin():
        if not request.path.startswith("/api/") or request.method in {"GET", "HEAD", "OPTIONS"}:
            return None

        origin = request.headers.get("Origin")
        if not origin:
            referer = request.headers.get("Referer")
            if referer:
                try:
                    parsed_referer = urlsplit(referer)
                    if parsed_referer.scheme and parsed_referer.netloc:
                        origin = f"{parsed_referer.scheme}://{parsed_referer.netloc}"
                except ValueError:
                    origin = None

        try:
            parsed_origin = urlsplit(origin or "")
            normalized_origin = (
                f"{parsed_origin.scheme}://{parsed_origin.netloc}"
                if parsed_origin.scheme and parsed_origin.netloc
                and not parsed_origin.path and not parsed_origin.query and not parsed_origin.fragment
                else None
            )
        except ValueError:
            normalized_origin = None
        trusted_origins = app.config.get("TRUSTED_ORIGINS", ())
        if normalized_origin not in trusted_origins:
            return jsonify({
                "success": False,
                "message": "Request origin is missing or not trusted.",
            }), 403
        return None

    @app.get("/api/health")
    def health():
        return jsonify({
            "success": True,
            "data": {
                "status": "ok"
            }
        }), 200

    @app.errorhandler(HTTPException)
    def handle_http_error(error):
        return jsonify({
            "success": False,
            "message": error.description
        }), error.code

    @app.errorhandler(Exception)
    def handle_unexpected_error(error):
        # Do not log exception text or tracebacks that could contain request data.
        app.logger.error("Unexpected server error while processing an API request.")

        return jsonify({
            "success": False,
            "message": "Internal server error"
        }), 500

    from backend.routes.admin import bp as admin_accounts_bp
    from backend.routes.auth import bp as auth_bp
    from backend.routes.analytics import bp as analytics_bp
    from backend.routes.complaints import admin_bp as complaint_admin_bp
    from backend.routes.complaints import bp as complaints_bp
    from backend.routes.complaints import department_bp as complaint_department_bp
    from backend.routes.departments import bp as departments_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(departments_bp)
    app.register_blueprint(admin_accounts_bp)
    app.register_blueprint(complaints_bp)
    app.register_blueprint(complaint_admin_bp)
    app.register_blueprint(complaint_department_bp)
    app.register_blueprint(analytics_bp)

    return app


if __name__ == "__main__":
    app = create_app()

    app.run(
        host=app.config["HOST"],
        port=app.config["PORT"],
        debug=app.config["DEBUG"]
    )
