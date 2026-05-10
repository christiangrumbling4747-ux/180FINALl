import os

from dotenv import load_dotenv
from flask import Flask, render_template

from .extensions import csrf, db, login_manager


def create_app() -> Flask:
    load_dotenv()

    app = Flask(__name__, instance_relative_config=False)
    app.config.from_object("app.config.Config")

    @app.errorhandler(403)
    def forbidden(_err):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(_err):
        return render_template("errors/404.html"), 404

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    with app.app_context():
        try:
            print(f"DB (active): {db.engine.url.render_as_string(hide_password=True)}")
        except Exception:
            pass

        from .auth.routes import auth_bp
        from .account.routes import account_bp
        from .catalog.routes import catalog_bp
        from .cart.routes import cart_bp
        from .orders.routes import orders_bp
        from .chat.routes import chat_bp
        from .manage.routes import manage_bp
        from .reviews.routes import reviews_bp
        from .complaints.routes import complaints_bp
        from .main.routes import main_bp
        from .cli import register_cli

        app.register_blueprint(main_bp)
        app.register_blueprint(auth_bp, url_prefix="/auth")
        app.register_blueprint(account_bp)
        app.register_blueprint(catalog_bp)
        app.register_blueprint(cart_bp)
        app.register_blueprint(orders_bp)
        app.register_blueprint(chat_bp)
        app.register_blueprint(manage_bp)
        app.register_blueprint(reviews_bp)
        app.register_blueprint(complaints_bp)

        register_cli(app)

        if app.config.get("AUTO_CREATE_TABLES", True):
            db.create_all()

    return app
