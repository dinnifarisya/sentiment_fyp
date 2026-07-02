# =================================================
# app.py
# Main Flask Application Entry Point
# =================================================
# This is the first file Flask reads when you
# run your website. It creates the app, loads
# settings, connects the database, and registers
# all the URL routes.
# =================================================

from flask import Flask, request
from config import Config
import os
from flask_wtf.csrf import CSRFProtect, generate_csrf
from werkzeug.middleware.proxy_fix import ProxyFix

# =================================================
# Create Flask Application
# =================================================
# Flask(__name__) creates your web application.
# __name__ tells Flask where to look for
# templates and static files.
# =================================================
app = Flask(__name__)

# Load settings from config.py
# All settings like SECRET_KEY, DATABASE path
# are now available through app.config
app.config.from_object(Config)
# Reload HTML templates when files change (local dev).
app.config['TEMPLATES_AUTO_RELOAD'] = True
# Trust HF reverse proxy so HTTPS sessions/cookies work correctly.
app.wsgi_app = ProxyFix(
    app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1
)
csrf = CSRFProtect(app)


@app.before_request
def seed_csrf_token():
    """Ensure session has a CSRF token before any form POST (HF proxy fix)."""
    if request.method in ('GET', 'HEAD', 'OPTIONS'):
        generate_csrf()


# =================================================
# Ensure Required Folders Exist
# =================================================
# Create uploads folder if it does not exist
# exist_ok=True means no error if already exists
# =================================================
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs('database', exist_ok=True)

# =================================================
# Initialize Database
# =================================================
from database.db import init_db
init_db(app)

# =================================================
# Initialize Login Manager
# =================================================
# Flask-Login handles user sessions
# It remembers who is logged in
# =================================================
from flask_login import LoginManager
login_manager = LoginManager()
login_manager.init_app(app)

# Where to redirect if user tries to access
# a page that requires login
login_manager.login_view = 'auth.login'
login_manager.login_message = (
    'Please login to access this page.'
)

# =================================================
# User Loader
# =================================================
# Flask-Login calls this function to get the
# current user from the database using their ID
# stored in the session cookie.
# =================================================
from routes.auth import User
import sqlite3

@login_manager.user_loader
def load_user(user_id):
    db = sqlite3.connect(app.config['DATABASE'])
    db.row_factory = sqlite3.Row
    user = db.execute(
        'SELECT * FROM users WHERE id = ?',
        (user_id,)
    ).fetchone()
    db.close()
    if user:
        return User(user['id'], user['email'])
    return None

# =================================================
# Register Blueprints (URL Routes)
# =================================================
# Blueprints are groups of related routes.
# We split routes into separate files to keep
# app.py clean and organized.
# =================================================

# Main routes (home, analyze, results)
from routes.main import main
app.register_blueprint(main)

# Authentication routes (login, register, logout)
from routes.auth import auth
app.register_blueprint(auth)

# Dashboard routes (history, saved analyses)
from routes.dashboard import dashboard
app.register_blueprint(dashboard)


# =================================================
# Warm up the RoBERTa model at startup
# =================================================
# Loading the model takes 20-60s the first time
# (it downloads/reads ~500MB). We do this in a
# background thread so the web page is available
# immediately, and the FIRST real analysis is fast
# because the model is already in memory.
# =================================================
import threading

def _warmup_model():
    try:
        from models.roberta_model import _get_classifier
        _get_classifier()
    except Exception as e:
        print(f">>> [warmup] model warmup skipped: {e}")

threading.Thread(target=_warmup_model, daemon=True).start()


# =================================================
# Run The Application
# =================================================
# debug=True shows error details in browser
# Useful during development
# NEVER use debug=True in production
# =================================================
if __name__ == '__main__':
    import os
    port = int(os.environ.get('PORT', 7860))
    app.run(
        host='0.0.0.0',
        port=port,
        debug=False
    )