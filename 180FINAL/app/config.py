import os


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-secret-key")
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "sqlite:///app.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # No auto-create.
    AUTO_CREATE_TABLES = os.environ.get("AUTO_CREATE_TABLES", "0").strip().lower() not in {
        "0",
        "false",
        "no",
        "off",
    }

    # No auto-seed.
    AUTO_SEED_DEMO = os.environ.get("AUTO_SEED_DEMO", "0").strip().lower() not in {
        "0",
        "false",
        "no",
        "off",
    }
    DEMO_PRODUCTS_COUNT = int(os.environ.get("DEMO_PRODUCTS_COUNT", "12"))

    # Limit upload size (bytes). Default: 10MB.
    MAX_CONTENT_LENGTH = int(os.environ.get("MAX_CONTENT_LENGTH", str(10 * 1024 * 1024)))
