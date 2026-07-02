# =================================================
# routes/dashboard.py
# Dashboard Routes
# =================================================
# Handles:
#   /dashboard → show analysis history
#   /save      → save current analysis
#   /dashboard/session/<id> → view saved session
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


def _normalize_analysis(row):
    """Convert DB row to a safe dict for templates."""
    data = dict(row)
    data['neutral_count'] = data.get('neutral_count') or 0
    data['positive_count'] = data.get('positive_count') or 0
    data['negative_count'] = data.get('negative_count') or 0
    data['total_reviews'] = data.get('total_reviews') or 0
    data['product_id'] = data.get('product_id')
    created = data.get('created_at') or ''
    data['created_at'] = str(created)[:10]
    return data

# =================================================
# Dashboard Home
# =================================================
@dashboard.route('/dashboard')
@login_required
def index():
    db = get_db()
    rows = db.execute(
        '''SELECT * FROM analysis_sessions
           WHERE user_id = ?
           ORDER BY created_at DESC''',
        (current_user.id,)
    ).fetchall()
    db.close()

    analyses = [_normalize_analysis(r) for r in rows]

    return render_template(
        'dashboard.html',
        analyses=analyses
    )

# =================================================
# View Saved Session (FR-04 history details)
# =================================================
@dashboard.route('/dashboard/session/<int:session_id>')
@login_required
def view_session(session_id):
    from routes.main import (
        build_results_context,
        load_session_json,
    )

    db = get_db()
    session_row = db.execute(
        '''SELECT * FROM analysis_sessions
           WHERE id = ? AND user_id = ?''',
        (session_id, current_user.id)
    ).fetchone()

    if not session_row:
        db.close()
        flash('Session not found.')
        return redirect(url_for('dashboard.index'))

    results = []
    product_id = session_row['product_id']

    if product_id:
        review_rows = db.execute(
            '''SELECT * FROM reviews
               WHERE product_id = ?
               ORDER BY id''',
            (product_id,)
        ).fetchall()
        for r in review_rows:
            results.append({
                'review': r['review_text'],
                'vader': r['vader_sentiment'],
                'roberta': r['roberta_sentiment'],
                'sarcasm': bool(r['is_sarcasm']),
                'mixed': bool(r['is_mixed']),
            })

    db.close()

    if not results:
        payload = load_session_json(session_id)
        if payload and payload.get('results'):
            results = payload['results']

    if not results:
        flash(
            'No stored review details for this session. '
            'Run a new analysis and save again.'
        )
        return redirect(url_for('dashboard.index'))

    roberta_counts = {
        'positive': sum(
            1 for r in results if r['roberta'] == 'positive'
        ),
        'neutral': sum(
            1 for r in results if r['roberta'] == 'neutral'
        ),
        'negative': sum(
            1 for r in results if r['roberta'] == 'negative'
        ),
    }

    vader_counts = {
        'positive': sum(
            1 for r in results if r['vader'] == 'positive'
        ),
        'neutral': sum(
            1 for r in results if r['vader'] == 'neutral'
        ),
        'negative': sum(
            1 for r in results if r['vader'] == 'negative'
        ),
    }

    ctx = build_results_context(
        results,
        roberta_counts,
        vader_counts,
        saved_session=True,
        session_name=session_row['session_name'],
    )
    return render_template('results.html', **ctx)

# =================================================
# Save Analysis Route
# =================================================
@dashboard.route('/save_analysis', methods=['POST'])
@login_required
def save_analysis():
    from routes.main import load_results, save_session_json

    last_results = load_results(session.get('result_token'))
    results_detail = (
        last_results['results'] if last_results else []
    )

    if not last_results:
        flash('No analysis to save.')
        return redirect(url_for('dashboard.index'))

    session_name = request.form.get(
        'session_name', 'My Analysis'
    )
    product_name = session_name

    db = get_db()

    # Save product first so we can link the session to its reviews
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
            last_results['roberta_counts'].get('positive', 0),
            last_results['roberta_counts'].get('negative', 0),
            last_results['roberta_counts'].get('neutral', 0)
        )
    )
    product_id = product_cursor.lastrowid

    session_cursor = db.execute(
        '''INSERT INTO analysis_sessions
           (user_id, session_name, total_reviews,
            positive_count, negative_count,
            neutral_count, product_id)
           VALUES (?, ?, ?, ?, ?, ?, ?)''',
        (
            current_user.id,
            session_name,
            last_results['total'],
            last_results['roberta_counts'].get('positive', 0),
            last_results['roberta_counts'].get('negative', 0),
            last_results['roberta_counts'].get('neutral', 0),
            product_id,
        )
    )
    session_id = session_cursor.lastrowid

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

    save_session_json(session_id, last_results)

    flash('Analysis saved. View it anytime from your dashboard.')
    return redirect(url_for('dashboard.index'))
