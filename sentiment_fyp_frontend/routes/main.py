# =================================================
# routes/main.py
# Main Page Routes
# =================================================

from flask import (
    Blueprint, render_template,
    request, redirect, url_for,
    session, flash, Response
)
import pandas as pd
import os
import io
import csv
import json
import uuid
from collections import Counter
from config import Config
from models.text_utils import (
    preprocess_text, preprocess_for_keywords
)
import sys

main = Blueprint('main', __name__)


def _log(msg):
    print(f">>> [main] {msg}", file=sys.stderr, flush=True)

# =================================================
# Server-side results store
# =================================================
# Analysis results are too large for Flask's 4KB
# session cookie. Storing them in the cookie makes
# it overflow and the browser silently drops it,
# which loses the uploaded file path and breaks the
# analysis flow. So we save results to a small JSON
# file on the server and keep only a short token in
# the session cookie.
# =================================================
RESULTS_STORE_DIR = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    'session_data'
)
os.makedirs(RESULTS_STORE_DIR, exist_ok=True)


def store_results(payload):
    token = uuid.uuid4().hex
    path = os.path.join(
        RESULTS_STORE_DIR, token + '.json'
    )
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(payload, f)
    return token


def load_results(token):
    if not token:
        return None
    path = os.path.join(
        RESULTS_STORE_DIR, token + '.json'
    )
    if not os.path.exists(path):
        return None
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return None


def flag_rating_mismatch(rating, vader_pred, roberta_pred):
    # Rule-based alert: star rating conflicts with
    # at least one model's text-based sentiment.
    try:
        rating = float(rating)
    except (TypeError, ValueError):
        return False
    if rating <= 2 and (
        vader_pred == 'positive' or roberta_pred == 'positive'
    ):
        return True
    if rating >= 4 and (
        vader_pred == 'negative' or roberta_pred == 'negative'
    ):
        return True
    return False


def flag_models_disagree(vader_pred, roberta_pred):
    # Only positive vs negative disagreement (not neutral).
    return (
        (vader_pred == 'positive' and roberta_pred == 'negative')
        or (vader_pred == 'negative' and roberta_pred == 'positive')
    )


def load_reviews_dataframe(filepath):
    """Load uploaded CSV, XLSX, or TXT into a DataFrame."""
    ext = filepath.rsplit('.', 1)[-1].lower()
    if ext == 'csv':
        return pd.read_csv(
            filepath,
            engine='python',
            on_bad_lines='skip'
        )
    if ext == 'xlsx':
        return pd.read_excel(filepath)
    if ext == 'txt':
        with open(filepath, encoding='utf-8', errors='ignore') as f:
            lines = [
                line.strip()
                for line in f
                if line.strip()
            ]
        return pd.DataFrame({'review_text': lines})
    raise ValueError(f'Unsupported file type: {ext}')

# =================================================
# Landing Page
# =================================================
@main.route('/')
def index():
    return render_template('index.html')


def get_sample_report_payload():
    """Static demo results for the Sample Report page (no model run)."""
    results = [
        {
            'review': (
                'Absolutely love these cookies, so fresh and '
                'delicious. Best snack I have ever bought!'
            ),
            'vader': 'positive',
            'roberta': 'positive',
            'sarcasm': False,
            'mixed': False,
        },
        {
            'review': (
                'Terrible. The chips were stale and the bag was '
                'already opened when it arrived.'
            ),
            'vader': 'negative',
            'roberta': 'negative',
            'sarcasm': False,
            'mixed': False,
        },
        {
            'review': (
                "It's okay, nothing special. Does the job but I "
                'probably would not buy it again.'
            ),
            'vader': 'neutral',
            'roberta': 'neutral',
            'sarcasm': False,
            'mixed': False,
        },
        {
            'review': (
                'Oh fantastic, the chocolate arrived completely '
                'melted and ruined. Just great.'
            ),
            'vader': 'positive',
            'roberta': 'positive',
            'sarcasm': True,
            'mixed': True,
        },
        {
            'review': (
                'The coffee tastes burnt and bitter, very '
                'disappointed with the quality.'
            ),
            'vader': 'negative',
            'roberta': 'negative',
            'sarcasm': False,
            'mixed': False,
        },
        {
            'review': (
                'Great value for money, the tea is aromatic and '
                'soothing. Highly recommend it.'
            ),
            'vader': 'positive',
            'roberta': 'positive',
            'sarcasm': False,
            'mixed': False,
        },
        {
            'review': (
                'Expired product! The expiry date had already passed '
                'when I received the item.'
            ),
            'vader': 'negative',
            'roberta': 'negative',
            'sarcasm': False,
            'mixed': False,
        },
        {
            'review': (
                'Not bad at all, honestly it exceeded my '
                'expectations for the price.'
            ),
            'vader': 'positive',
            'roberta': 'positive',
            'sarcasm': False,
            'mixed': False,
        },
    ]
    roberta_counts = {
        'positive': 4,
        'neutral': 1,
        'negative': 3,
    }
    vader_counts = {
        'positive': 4,
        'neutral': 1,
        'negative': 3,
    }
    return results, roberta_counts, vader_counts


@main.route('/sample_report')
def sample_report():
    results, roberta_counts, vader_counts = get_sample_report_payload()
    ctx = build_results_context(
        results,
        roberta_counts,
        vader_counts,
        session_name='Snack Box Sample',
    )
    ctx['is_sample_report'] = True
    return render_template('results.html', **ctx)


# =================================================
# Analysis Page
# =================================================
@main.route('/analyze', methods=['GET', 'POST'])
def analyze():
    if request.method == 'POST':

        if 'file' not in request.files:
            flash('No file selected.')
            return redirect(request.url)

        file = request.files['file']

        if file.filename == '':
            flash('No file selected.')
            return redirect(request.url)

        allowed = Config.ALLOWED_EXTENSIONS
        ext = file.filename.rsplit('.', 1)[-1].lower()

        if ext not in allowed:
            flash('Only CSV, XLSX, and TXT files allowed.')
            return redirect(request.url)

        upload_token = uuid.uuid4().hex
        filename = f'{upload_token}.{ext}'
        filepath = os.path.join(
            Config.UPLOAD_FOLDER, filename
        )
        file.save(filepath)

        try:
            df = load_reviews_dataframe(filepath)
        except Exception as e:
            flash(f'Error reading file: {str(e)}')
            return redirect(request.url)

        if df.empty:
            flash('File contains no review text.')
            return redirect(request.url)

        columns = df.columns.tolist()
        session['filepath'] = filepath
        session['columns'] = columns

        return render_template(
            'analyze.html',
            columns=columns,
            step=2,
            upload_token=upload_token,
            upload_ext=ext
        )

    return render_template('analyze.html', step=1)

# =================================================
# Helper — Extract Keywords and Complaints
# =================================================
def extract_keywords(results):
    # Tokenize + stop-word removal for keyword summarization
    all_words = []
    for r in results:
        all_words.extend(preprocess_for_keywords(r['review']))
    top_keywords = Counter(all_words).most_common(8)

    negative_words = []
    for r in results:
        if r['roberta'] == 'negative':
            negative_words.extend(
                preprocess_for_keywords(r['review'])
            )
    top_complaints = Counter(
        negative_words
    ).most_common(5)

    return top_keywords, top_complaints


def generate_text_summary(
    total, roberta_counts, top_keywords, top_complaints
):
    """FR-05: short auto-generated prose summary."""
    if total == 0:
        return 'No reviews were analysed.'

    pos = roberta_counts.get('positive', 0)
    neg = roberta_counts.get('negative', 0)
    neu = roberta_counts.get('neutral', 0)
    pos_pct = round(pos / total * 100, 1)
    neg_pct = round(neg / total * 100, 1)

    if pos_pct >= 50:
        tone = (
            f'Overall sentiment is mostly positive '
            f'({pos_pct}% of {total} reviews).'
        )
    elif neg_pct >= 40:
        tone = (
            f'Overall sentiment leans negative '
            f'({neg_pct}% of {total} reviews).'
        )
    elif neu >= pos and neu >= neg:
        tone = (
            f'Sentiment is largely neutral across '
            f'{total} reviews ({neu} neutral).'
        )
    else:
        tone = f'Sentiment is mixed across {total} reviews.'

    praise = ''
    if top_keywords:
        words = ', '.join(w for w, _ in top_keywords[:3])
        praise = f' Customers often mention {words}.'
    elif pos > 0:
        praise = ' Positive reviews dominate this batch.'

    complaints = ''
    if top_complaints:
        words = ', '.join(w for w, _ in top_complaints[:3])
        complaints = (
            f' Common complaints relate to {words}.'
        )
    elif neg > 0:
        complaints = ' Some negative feedback was detected.'

    return (tone + praise + complaints).strip()


def saved_session_json_path(session_id):
    return os.path.join(
        RESULTS_STORE_DIR, f'session_{session_id}.json'
    )


def save_session_json(session_id, payload):
    path = saved_session_json_path(session_id)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(payload, f)


def load_session_json(session_id):
    path = saved_session_json_path(session_id)
    if not os.path.exists(path):
        return None
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return None


def build_results_context(
    results,
    roberta_counts,
    vader_counts,
    *,
    model_status='available',
    saved_session=False,
    session_name=None,
    original_row_count=None,
    max_reviews=None,
    was_sampled=False,
    sample_method=None,
):
    top_keywords, top_complaints = extract_keywords(results)
    total = len(results)
    return {
        'results': results,
        'roberta_counts': roberta_counts,
        'vader_counts': vader_counts,
        'total': total,
        'top_keywords': top_keywords,
        'top_complaints': top_complaints,
        'text_summary': generate_text_summary(
            total, roberta_counts,
            top_keywords, top_complaints
        ),
        'model_status': model_status,
        'saved_session': saved_session,
        'session_name': session_name,
        'original_row_count': original_row_count,
        'max_reviews': max_reviews or Config.MAX_REVIEWS_PER_ANALYSIS,
        'was_sampled': was_sampled,
        'sample_method': sample_method,
    }

# =================================================
# Run Analysis Route
# =================================================
@main.route('/run_analysis', methods=['POST'])
def run_analysis():
    from models.vader_model import analyze_vader
    from models.roberta_model import (
        analyze_roberta, RobertaUnavailableError
    )

    text_column = request.form.get('text_column')
    rating_column = request.form.get(
        'rating_column', None
    )
    upload_token = request.form.get('upload_token')
    upload_ext = request.form.get('upload_ext')

    filepath = None
    if upload_token and upload_ext:
        ext = upload_ext.lower().strip()
        if ext in Config.ALLOWED_EXTENSIONS:
            candidate = os.path.join(
                Config.UPLOAD_FOLDER,
                f'{upload_token}.{ext}'
            )
            if os.path.exists(candidate):
                filepath = candidate

    if not filepath:
        filepath = session.get('filepath')

    if not filepath or not os.path.exists(filepath):
        _log(
            'run_analysis redirect: file missing '
            f'(token={upload_token}, ext={upload_ext}, '
            f'session={session.get("filepath")})'
        )
        flash('Upload expired. Please upload again.')
        return redirect(url_for('main.analyze'))

    try:
        df = load_reviews_dataframe(filepath)
    except Exception as e:
        flash(f'Error reading file: {str(e)}')
        return redirect(url_for('main.analyze'))

    original_row_count = len(df)
    max_reviews = Config.MAX_REVIEWS_PER_ANALYSIS
    was_sampled = len(df) > max_reviews
    if was_sampled:
        df = df.sample(
            n=max_reviews,
            random_state=42
        ).reset_index(drop=True)
    sample_method = 'random' if was_sampled else None

    if not text_column or text_column not in df.columns:
        _log(
            'run_analysis redirect: invalid text column '
            f'({text_column!r}, available={df.columns.tolist()})'
        )
        flash('Please select a valid text column.')
        return redirect(url_for('main.analyze'))

    reviews = df[text_column].dropna().astype(str).tolist()
    reviews = [preprocess_text(r) for r in reviews]

    ratings = None
    if rating_column and rating_column != 'none':
        ratings = df[rating_column].tolist()

    vader_results = analyze_vader(reviews)
    model_status = 'available'
    try:
        roberta_results = analyze_roberta(reviews)
    except RobertaUnavailableError:
        model_status = 'unavailable'
        roberta_results = ['unavailable'] * len(reviews)
        flash(
            'VADER-only analysis: RoBERTa is temporarily '
            'unavailable.'
        )

    results = []
    for i, review in enumerate(reviews):
        vader_pred = vader_results[i]
        roberta_pred = roberta_results[i]

        sarcasm = False
        if (
            model_status == 'available'
            and ratings and i < len(ratings)
        ):
            sarcasm = flag_rating_mismatch(
                ratings[i], vader_pred, roberta_pred
            )

        mixed = (
            flag_models_disagree(vader_pred, roberta_pred)
            if model_status == 'available' else False
        )

        results.append({
            'review': str(review)[:200],
            'vader': vader_pred,
            'roberta': roberta_pred,
            'sarcasm': sarcasm,
            'mixed': mixed
        })

    roberta_counts = {
        'positive': sum(
            1 for r in results
            if r['roberta'] == 'positive'
        ),
        'neutral': sum(
            1 for r in results
            if r['roberta'] == 'neutral'
        ),
        'negative': sum(
            1 for r in results
            if r['roberta'] == 'negative'
        )
    }
    if model_status == 'unavailable':
        roberta_counts = {
            'positive': 0,
            'neutral': 0,
            'negative': 0
        }

    vader_counts = {
        'positive': sum(
            1 for r in results
            if r['vader'] == 'positive'
        ),
        'neutral': sum(
            1 for r in results
            if r['vader'] == 'neutral'
        ),
        'negative': sum(
            1 for r in results
            if r['vader'] == 'negative'
        )
    }

    top_keywords, top_complaints = (
        extract_keywords(results)
    )

    session['result_token'] = store_results({
        'total': len(results),
        'roberta_counts': roberta_counts,
        'vader_counts': vader_counts,
        'results': results
    })

    ctx = build_results_context(
        results, roberta_counts, vader_counts,
        model_status=model_status,
        original_row_count=original_row_count,
        max_reviews=max_reviews,
        was_sampled=was_sampled,
        sample_method=sample_method,
    )
    return render_template('results.html', **ctx)

# =================================================
# Analyze Pasted Text Route
# =================================================
@main.route('/analyze_text', methods=['POST'])
def analyze_text():
    from models.vader_model import analyze_vader
    from models.roberta_model import (
        analyze_roberta, RobertaUnavailableError
    )

    text_input = request.form.get('text_input', '')

    if not text_input.strip():
        flash('Please enter some reviews.')
        return redirect(url_for('main.analyze'))

    reviews = [
        line.strip()
        for line in text_input.split('\n')
        if line.strip()
    ]

    original_row_count = len(reviews)
    max_reviews = Config.MAX_REVIEWS_PER_ANALYSIS
    was_sampled = len(reviews) > max_reviews
    if was_sampled:
        reviews = reviews[:max_reviews]
    sample_method = 'truncated' if was_sampled else None

    reviews = [preprocess_text(r) for r in reviews]

    vader_results = analyze_vader(reviews)
    model_status = 'available'
    try:
        roberta_results = analyze_roberta(reviews)
    except RobertaUnavailableError:
        model_status = 'unavailable'
        roberta_results = ['unavailable'] * len(reviews)
        flash(
            'VADER-only analysis: RoBERTa is temporarily '
            'unavailable.'
        )

    results = []
    for i, review in enumerate(reviews):
        vader_pred = vader_results[i]
        roberta_pred = roberta_results[i]
        mixed = (
            flag_models_disagree(vader_pred, roberta_pred)
            if model_status == 'available' else False
        )

        results.append({
            'review': str(review)[:200],
            'vader': vader_pred,
            'roberta': roberta_pred,
            'sarcasm': False,
            'mixed': mixed
        })

    roberta_counts = {
        'positive': sum(
            1 for r in results
            if r['roberta'] == 'positive'
        ),
        'neutral': sum(
            1 for r in results
            if r['roberta'] == 'neutral'
        ),
        'negative': sum(
            1 for r in results
            if r['roberta'] == 'negative'
        )
    }
    if model_status == 'unavailable':
        roberta_counts = {
            'positive': 0,
            'neutral': 0,
            'negative': 0
        }

    vader_counts = {
        'positive': sum(
            1 for r in results
            if r['vader'] == 'positive'
        ),
        'neutral': sum(
            1 for r in results
            if r['vader'] == 'neutral'
        ),
        'negative': sum(
            1 for r in results
            if r['vader'] == 'negative'
        )
    }

    top_keywords, top_complaints = (
        extract_keywords(results)
    )

    session['result_token'] = store_results({
        'total': len(results),
        'roberta_counts': roberta_counts,
        'vader_counts': vader_counts,
        'results': results
    })

    ctx = build_results_context(
        results, roberta_counts, vader_counts,
        model_status=model_status,
        original_row_count=original_row_count,
        max_reviews=max_reviews,
        was_sampled=was_sampled,
        sample_method=sample_method,
    )
    return render_template('results.html', **ctx)

# =================================================
# Download Results as CSV
# =================================================
@main.route('/download_results')
def download_results():
    payload = load_results(session.get('result_token'))
    results = payload['results'] if payload else []

    if not results:
        flash('No results to download.')
        return redirect(url_for('main.analyze'))

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        'Review', 'VADER', 'RoBERTa',
        'Possible Sarcasm', 'Mixed Sentiment'
    ])
    for r in results:
        writer.writerow([
            r['review'], r['vader'],
            r['roberta'], r['sarcasm'],
            r['mixed']
        ])

    output.seek(0)
    return Response(
        output,
        mimetype='text/csv',
        headers={
            'Content-Disposition':
            'attachment; '
            'filename=sentiment_results.csv'
        }
    )

# =================================================
# Customer Page — Browse Products
# =================================================
@main.route('/customer')
def customer():
    import sqlite3
    db = sqlite3.connect(Config.DATABASE)
    db.row_factory = sqlite3.Row

    products = db.execute(
        '''SELECT * FROM products
           ORDER BY created_at DESC'''
    ).fetchall()
    db.close()

    return render_template(
        'customer.html',
        products=products,
        selected_product=None,
        reviews=[],
        search_query=''
    )


# =================================================
# Customer Page — View Product Reviews
# =================================================
@main.route('/customer/<int:product_id>')
def customer_product(product_id):
    import sqlite3

    filter_sentiment = request.args.get(
        'filter', 'all'
    )
    search_query = request.args.get('q', '').strip()

    db = sqlite3.connect(Config.DATABASE)
    db.row_factory = sqlite3.Row

    # Get all products for sidebar
    products = db.execute(
        '''SELECT * FROM products
           ORDER BY created_at DESC'''
    ).fetchall()

    # Get selected product
    product = db.execute(
        'SELECT * FROM products WHERE id = ?',
        (product_id,)
    ).fetchone()

    if not product:
        flash('Product not found.')
        return redirect(url_for('main.customer'))

    # Build review query with optional sentiment + keyword filter
    sql = (
        'SELECT * FROM reviews WHERE product_id = ?'
    )
    params = [product_id]

    if filter_sentiment != 'all':
        sql += ' AND roberta_sentiment = ?'
        params.append(filter_sentiment)

    if search_query:
        sql += ' AND LOWER(review_text) LIKE ?'
        params.append(f'%{search_query.lower()}%')

    sql += ' ORDER BY id DESC'
    reviews = db.execute(sql, params).fetchall()

    db.close()

    return render_template(
        'customer.html',
        products=products,
        selected_product=product,
        reviews=reviews,
        filter_sentiment=filter_sentiment,
        search_query=search_query
    )