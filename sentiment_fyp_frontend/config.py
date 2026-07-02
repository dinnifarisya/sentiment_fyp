# =================================================
# config.py
# Project configuration settings
# =================================================
# This file stores all settings in one place.
# If we need to change something like the database
# path or secret key, we only change it here.
# =================================================

import os

class Config:
    # Secret key — used to encrypt user sessions
    # Read from the environment in production (set a
    # SECRET_KEY secret on the Hugging Face Space);
    # falls back to a default for local development.
    _secret_key = os.environ.get('SECRET_KEY')
    _flask_env = os.environ.get(
        'FLASK_ENV', 'development'
    ).lower()
    _is_hf_space = bool(
        os.environ.get('SPACE_ID')
        or os.environ.get('HF_SPACE_ID')
        or os.environ.get('SPACE_REPO_NAME')
    )
    _in_production = bool(_secret_key)

    if _secret_key:
        SECRET_KEY = _secret_key
    elif _flask_env == 'development' and not _is_hf_space:
        # Dev-only fallback for local runs.
        SECRET_KEY = 'dev-only-local-secret-key'
    else:
        raise RuntimeError(
            'SECRET_KEY is required in production. '
            'Set the SECRET_KEY environment variable.'
        )

    # Database location
    # os.path.abspath gets the full path
    # os.path.dirname gets the folder of this file
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    DATABASE = os.path.join(BASE_DIR, 'database', 'sentiment.db')

    # Upload folder for CSV files
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')

    # Maximum file size: 100MB
    MAX_CONTENT_LENGTH = 100 * 1024 * 1024

    # Allowed file types for upload
    ALLOWED_EXTENSIONS = {'csv', 'xlsx', 'txt'}

    # Max reviews analysed per session (CPU demo limit)
    MAX_REVIEWS_PER_ANALYSIS = 20

    # Session + CSRF — HF Spaces sits behind an HTTPS reverse proxy.
    # If SECRET_KEY is set (HF production), use secure HTTPS cookies.
    SESSION_COOKIE_SECURE = _in_production
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    WTF_CSRF_SSL_STRICT = False
    WTF_CSRF_TIME_LIMIT = None
    PREFERRED_URL_SCHEME = 'https' if _in_production else 'http'

# =================================================
# Model path
# Points to your fine-tuned model on HF Hub
# =================================================
    MODEL_PATH = 'dinnifrisya/sentiment-fyp-roberta'