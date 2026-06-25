# =================================================
# database/db.py
# Database Setup and Connection
# =================================================
# SQLite is a file-based database.
# No server needed. One file = entire database.
# Perfect for FYP demo scope.
# =================================================

import sqlite3
from flask import g

def get_db(app):
    # g is Flask's special object that stores
    # data for ONE request only
    # Each web request gets its own database
    # connection
    if 'db' not in g:
        g.db = sqlite3.connect(
            app.config['DATABASE'],
            detect_types=sqlite3.PARSE_DECLTYPES
        )
        # Row factory makes results accessible
        # like dictionaries: row['column_name']
        # instead of row[0], row[1]
        g.db.row_factory = sqlite3.Row
    return g.db

def close_db(e=None):
    # Called automatically after each request
    # Closes the database connection cleanly
    db = g.pop('db', None)
    if db is not None:
        db.close()

def init_db(app):
    # Creates database tables if they do not exist
    # Called once when app starts
    with app.app_context():
        db = sqlite3.connect(app.config['DATABASE'])

        # Create users table
        db.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                created_at DATETIME
                    DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Create analysis sessions table
        # Stores each analysis a user saves
        db.execute('''
            CREATE TABLE IF NOT EXISTS
            analysis_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                session_name TEXT,
                total_reviews INTEGER,
                positive_count INTEGER,
                negative_count INTEGER,
                neutral_count INTEGER,
                vader_accuracy REAL,
                roberta_accuracy REAL,
                created_at DATETIME
                    DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id)
                    REFERENCES users (id)
            )
        ''')

# Create products table
# Sellers upload products
# Customers browse them
        db.execute('''
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                product_name TEXT NOT NULL,
                total_reviews INTEGER DEFAULT 0,
                positive_count INTEGER DEFAULT 0,
                negative_count INTEGER DEFAULT 0,
                neutral_count INTEGER DEFAULT 0,
                created_at DATETIME
                    DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id)
                    REFERENCES users(id)
            )
        ''')

        # Create reviews table
        # Stores individual reviews per product
        db.execute('''
            CREATE TABLE IF NOT EXISTS reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER,
                review_text TEXT,
                vader_sentiment TEXT,
                roberta_sentiment TEXT,
                is_sarcasm INTEGER DEFAULT 0,
                is_mixed INTEGER DEFAULT 0,
                created_at DATETIME
                    DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (product_id)
                    REFERENCES products(id)
            )
        ''')
        
        db.commit()
        db.close()

    # Register close_db to run after each request
    app.teardown_appcontext(close_db)
    print("Database initialized.")