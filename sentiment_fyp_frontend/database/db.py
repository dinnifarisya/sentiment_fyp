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

    # Migration: link saved sessions to stored product/reviews
    _migrate_add_product_id(app)
    _migrate_add_neutral_count(app)
    _migrate_backfill_product_id(app)
    seed_demo_products_if_empty(app)

    app.teardown_appcontext(close_db)
    print("Database initialized.")


def _migrate_add_product_id(app):
    with app.app_context():
        db = sqlite3.connect(app.config['DATABASE'])
        try:
            db.execute(
                'ALTER TABLE analysis_sessions '
                'ADD COLUMN product_id INTEGER'
            )
            db.commit()
        except sqlite3.OperationalError:
            pass
        db.close()


def _migrate_add_neutral_count(app):
    with app.app_context():
        db = sqlite3.connect(app.config['DATABASE'])
        try:
            db.execute(
                'ALTER TABLE analysis_sessions '
                'ADD COLUMN neutral_count INTEGER DEFAULT 0'
            )
            db.commit()
        except sqlite3.OperationalError:
            pass
        db.close()


def _migrate_backfill_product_id(app):
    """Link old saved sessions to products by matching name."""
    with app.app_context():
        db = sqlite3.connect(app.config['DATABASE'])
        db.execute('''
            UPDATE analysis_sessions
            SET product_id = (
                SELECT p.id FROM products p
                WHERE p.product_name = analysis_sessions.session_name
                  AND (p.user_id = analysis_sessions.user_id
                       OR analysis_sessions.user_id IS NULL)
                ORDER BY p.id DESC
                LIMIT 1
            )
            WHERE product_id IS NULL
        ''')
        db.commit()
        db.close()


def _rating_to_sentiment(rating):
    try:
        rating = float(rating)
    except (TypeError, ValueError):
        return 'neutral'
    if rating >= 4:
        return 'positive'
    if rating <= 2:
        return 'negative'
    return 'neutral'


def seed_demo_products_if_empty(app):
    """Seed one demo product so Customer View is never empty."""
    import csv
    import os

    with app.app_context():
        db = sqlite3.connect(app.config['DATABASE'])
        count = db.execute(
            'SELECT COUNT(*) FROM products'
        ).fetchone()[0]
        if count > 0:
            db.close()
            return

        demo_path = os.path.join(
            os.path.dirname(
                os.path.dirname(os.path.dirname(__file__))
            ),
            'demo_datasets',
            'sample_clear_sentiments.csv'
        )
        if not os.path.exists(demo_path):
            db.close()
            return

        rows = []
        with open(demo_path, encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                text = (row.get('review_text') or '').strip()
                if not text:
                    continue
                sentiment = _rating_to_sentiment(
                    row.get('rating')
                )
                rows.append((text, sentiment))

        if not rows:
            db.close()
            return

        pos = sum(1 for _, s in rows if s == 'positive')
        neg = sum(1 for _, s in rows if s == 'negative')
        neu = sum(1 for _, s in rows if s == 'neutral')

        cur = db.execute(
            '''INSERT INTO products
               (user_id, product_name, total_reviews,
                positive_count, negative_count,
                neutral_count)
               VALUES (NULL, ?, ?, ?, ?, ?)''',
            ('Demo Granola (sample)', len(rows), pos, neg, neu)
        )
        product_id = cur.lastrowid

        for text, sentiment in rows:
            db.execute(
                '''INSERT INTO reviews
                   (product_id, review_text,
                    vader_sentiment, roberta_sentiment,
                    is_sarcasm, is_mixed)
                   VALUES (?, ?, ?, ?, 0, 0)''',
                (product_id, text, sentiment, sentiment)
            )

        db.commit()
        db.close()
        print('Seeded demo product for Customer View.')