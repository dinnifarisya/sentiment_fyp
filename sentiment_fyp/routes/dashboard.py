# =================================================
# routes/dashboard.py
# Dashboard Routes
# =================================================
# Handles:
#   /dashboard → show analysis history
#   /save      → save current analysis
# =================================================

from flask import (
    Blueprint, render_template,
    request, redirect, url_for,
    flash, session
)
from flask_login import login_required, current_user
import sqlite3
from config import Config

dashboard = Blueprint('dashboard', __name__)

def get_db():
    db = sqlite3.connect(Config.DATABASE)
    db.row_factory = sqlite3.Row
    return db

# =================================================
# Dashboard Home
# =================================================
@dashboard.route('/dashboard')
@login_required
def index():
    # Get user's past analyses from database
    db = get_db()
    analyses = db.execute(
        '''SELECT * FROM analysis_sessions
           WHERE user_id = ?
           ORDER BY created_at DESC''',
        (current_user.id,)
    ).fetchall()
    db.close()

    return render_template(
        'dashboard.html',
        analyses=analyses
    )

# =================================================
# Save Analysis Route
# =================================================
@dashboard.route('/save_analysis', methods=['POST'])
@login_required
def save_analysis():
    from flask import session
    import sqlite3

    last_results = session.get('last_results')
    results_detail = session.get('results_detail', [])

    if not last_results:
        flash('No analysis to save.')
        return redirect(url_for('dashboard.index'))

    session_name = request.form.get(
        'session_name', 'My Analysis'
    )
    # Product name = same as session name
    product_name = session_name

    db = get_db()

    # Save to analysis_sessions
    cursor = db.execute(
        '''INSERT INTO analysis_sessions
           (user_id, session_name, total_reviews,
            positive_count, negative_count,
            neutral_count)
           VALUES (?, ?, ?, ?, ?, ?)''',
        (
            current_user.id,
            session_name,
            last_results['total'],
            last_results['roberta_counts']['positive'],
            last_results['roberta_counts']['negative'],
            last_results['roberta_counts']['neutral']
        )
    )

    # Save to products table
    # So customer can browse this product
    product_cursor = db.execute(
        '''INSERT INTO products
           (user_id, product_name, total_reviews,
            positive_count, negative_count,
            neutral_count)
           VALUES (?, ?, ?, ?, ?, ?)''',
        (
            current_user.id,
            product_name,
            last_results['total'],
            last_results['roberta_counts']['positive'],
            last_results['roberta_counts']['negative'],
            last_results['roberta_counts']['neutral']
        )
    )
    product_id = product_cursor.lastrowid

    # Save individual reviews to reviews table
    # So customer can see them filtered
    for r in results_detail:
        db.execute(
            '''INSERT INTO reviews
               (product_id, review_text,
                vader_sentiment,
                roberta_sentiment,
                is_sarcasm, is_mixed)
               VALUES (?, ?, ?, ?, ?, ?)''',
            (
                product_id,
                r['review'],
                r['vader'],
                r['roberta'],
                1 if r['sarcasm'] else 0,
                1 if r['mixed'] else 0
            )
        )

    db.commit()
    db.close()

    flash('Analysis saved. Customers can now '
          'view this product.')
    return redirect(url_for('dashboard.index'))