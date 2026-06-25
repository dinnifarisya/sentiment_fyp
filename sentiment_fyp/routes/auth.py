# =================================================
# routes/auth.py
# Authentication Routes
# =================================================
# Handles:
#   /register → create new account
#   /login    → sign in
#   /logout   → sign out
# =================================================

from flask import (
    Blueprint, render_template,
    request, redirect, url_for, flash
)
from flask_login import (
    login_user, logout_user,
    login_required, UserMixin
)
from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)
import sqlite3
from config import Config

auth = Blueprint('auth', __name__)

# =================================================
# User Class
# =================================================
# Flask-Login needs a User class with these
# specific methods and properties.
# UserMixin provides default implementations.
# =================================================
class User(UserMixin):
    def __init__(self, id, email):
        self.id = id
        self.email = email

def get_db():
    db = sqlite3.connect(Config.DATABASE)
    db.row_factory = sqlite3.Row
    return db

# =================================================
# Register Route
# =================================================
@auth.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        confirm = request.form.get('confirm_password')

        # Validate input
        if not email or not password:
            flash('Email and password required.')
            return redirect(request.url)

        if password != confirm:
            flash('Passwords do not match.')
            return redirect(request.url)

        if len(password) < 6:
            flash('Password must be at least 6 characters.')
            return redirect(request.url)

        # Hash password before storing
        # NEVER store plain text passwords
        hashed = generate_password_hash(password)

        # Save to database
        try:
            db = get_db()
            db.execute(
                'INSERT INTO users (email, password)'
                ' VALUES (?, ?)',
                (email, hashed)
            )
            db.commit()
            db.close()
            flash('Account created. Please login.')
            return redirect(url_for('auth.login'))

        except sqlite3.IntegrityError:
            # Email already exists (UNIQUE constraint)
            flash('Email already registered.')
            return redirect(request.url)

    return render_template('register.html')

# =================================================
# Login Route
# =================================================
@auth.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')

        # Find user in database
        db = get_db()
        user = db.execute(
            'SELECT * FROM users WHERE email = ?',
            (email,)
        ).fetchone()
        db.close()

        # Check if user exists and password matches
        if user and check_password_hash(
            user['password'], password
        ):
            # Create User object and log them in
            user_obj = User(user['id'], user['email'])
            login_user(user_obj)
            flash('Logged in successfully.')
            return redirect(url_for('dashboard.index'))
        else:
            flash('Invalid email or password.')

    return render_template('login.html')

# =================================================
# Logout Route
# =================================================
@auth.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Logged out successfully.')
    return redirect(url_for('main.index'))