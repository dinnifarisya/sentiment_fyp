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
import re
import io
import csv
from collections import Counter
from werkzeug.utils import secure_filename
from config import Config

main = Blueprint('main', __name__)

# =================================================
# Landing Page
# =================================================
@main.route('/')
def index():
    return render_template('index.html')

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

        allowed = {'csv', 'xlsx'}
        ext = file.filename.rsplit('.', 1)[-1].lower()

        if ext not in allowed:
            flash('Only CSV and XLSX files allowed.')
            return redirect(request.url)

        filename = secure_filename(file.filename)
        filepath = os.path.join(
            Config.UPLOAD_FOLDER, filename
        )
        file.save(filepath)

        try:
            if ext == 'csv':
                df = pd.read_csv(
                    filepath,
                    engine='python',
                    on_bad_lines='skip'
                )
            else:
                df = pd.read_excel(filepath)
        except Exception as e:
            flash(f'Error reading file: {str(e)}')
            return redirect(request.url)

        columns = df.columns.tolist()
        session['filepath'] = filepath
        session['columns'] = columns

        return render_template(
            'analyze.html',
            columns=columns,
            step=2
        )

    return render_template('analyze.html', step=1)

# =================================================
# Helper — Extract Keywords and Complaints
# =================================================
def extract_keywords(results):
    stop_words = {
        'the', 'a', 'an', 'is', 'it', 'its',
        'was', 'and', 'or', 'but', 'in', 'on',
        'at', 'to', 'for', 'of', 'with', 'this',
        'that', 'my', 'i', 'have', 'not', 'be',
        'are', 'very', 'so', 'they', 'just',
        'get', 'got', 'had', 'has', 'did', 'do',
        'would', 'could', 'will', 'can', 'no',
        'from', 'as', 'me', 'we', 'our', 'your'
    }

    # Top keywords from all reviews
    all_words = []
    for r in results:
        words = re.findall(
            r'\b[a-z]{4,}\b',
            r['review'].lower()
        )
        all_words.extend([
            w for w in words
            if w not in stop_words
        ])
    top_keywords = Counter(all_words).most_common(8)

    # Common complaints from negative reviews only
    negative_words = []
    for r in results:
        if r['roberta'] == 'negative':
            words = re.findall(
                r'\b[a-z]{4,}\b',
                r['review'].lower()
            )
            negative_words.extend([
                w for w in words
                if w not in stop_words
            ])
    top_complaints = Counter(
        negative_words
    ).most_common(5)

    return top_keywords, top_complaints

# =================================================
# Run Analysis Route
# =================================================
@main.route('/run_analysis', methods=['POST'])
def run_analysis():
    from models.vader_model import analyze_vader
    from models.roberta_model import analyze_roberta

    text_column = request.form.get('text_column')
    rating_column = request.form.get(
        'rating_column', None
    )

    filepath = session.get('filepath')
    if not filepath:
        flash('Session expired. Please upload again.')
        return redirect(url_for('main.analyze'))

    ext = filepath.rsplit('.', 1)[-1].lower()
    if ext == 'csv':
        df = pd.read_csv(
            filepath,
            engine='python',
            on_bad_lines='skip'
        )
    else:
        df = pd.read_excel(filepath)

    # Random sample 10 rows
    if len(df) > 10:
        df = df.sample(
            n=10,
            random_state=42
        ).reset_index(drop=True)
        flash(
            '10 rows randomly sampled for analysis.'
        )

    # Clean HTML tags from reviews
    def clean_text(text):
        text = str(text)
        text = re.sub(r'<.*?>', ' ', text)
        text = re.sub(r'\s+', ' ', text)
        return text.strip()

    reviews = df[text_column].dropna().tolist()
    reviews = [clean_text(r) for r in reviews]

    ratings = None
    if rating_column and rating_column != 'none':
        ratings = df[rating_column].tolist()

    vader_results = analyze_vader(reviews)
    roberta_results = analyze_roberta(reviews)

    results = []
    for i, review in enumerate(reviews):
        vader_pred = vader_results[i]
        roberta_pred = roberta_results[i]

        sarcasm = False
        if ratings and i < len(ratings):
            try:
                rating = float(ratings[i])
                if (rating <= 2 and
                        roberta_pred == 'positive'):
                    sarcasm = True
                if (rating >= 4 and
                        roberta_pred == 'negative'):
                    sarcasm = True
            except:
                pass

        mixed = vader_pred != roberta_pred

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

    session['last_results'] = {
        'total': len(results),
        'roberta_counts': roberta_counts,
        'vader_counts': vader_counts
    }
    session['results_detail'] = results

    return render_template(
        'results.html',
        results=results,
        roberta_counts=roberta_counts,
        vader_counts=vader_counts,
        total=len(results),
        top_keywords=top_keywords,
        top_complaints=top_complaints
    )

# =================================================
# Analyze Pasted Text Route
# =================================================
@main.route('/analyze_text', methods=['POST'])
def analyze_text():
    from models.vader_model import analyze_vader
    from models.roberta_model import analyze_roberta

    text_input = request.form.get('text_input', '')

    if not text_input.strip():
        flash('Please enter some reviews.')
        return redirect(url_for('main.analyze'))

    reviews = [
        line.strip()
        for line in text_input.split('\n')
        if line.strip()
    ]

    if len(reviews) > 10:
        reviews = reviews[:10]
        flash('Limited to first 10 reviews.')

    vader_results = analyze_vader(reviews)
    roberta_results = analyze_roberta(reviews)

    results = []
    for i, review in enumerate(reviews):
        vader_pred = vader_results[i]
        roberta_pred = roberta_results[i]
        mixed = vader_pred != roberta_pred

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

    session['last_results'] = {
        'total': len(results),
        'roberta_counts': roberta_counts,
        'vader_counts': vader_counts
    }
    session['results_detail'] = results

    return render_template(
        'results.html',
        results=results,
        roberta_counts=roberta_counts,
        vader_counts=vader_counts,
        total=len(results),
        top_keywords=top_keywords,
        top_complaints=top_complaints
    )

# =================================================
# Download Results as CSV
# =================================================
@main.route('/download_results')
def download_results():
    results = session.get('results_detail', [])

    if not results:
        flash('No results to download.')
        return redirect(url_for('main.analyze'))

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        'Review', 'VADER', 'RoBERTa',
        'Sarcasm', 'Mixed'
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
# Test Route — Remove before submission
# =================================================
@main.route('/test_results')
def test_results():
    results = [
        {
            'review': 'This product is amazing!',
            'vader': 'positive',
            'roberta': 'positive',
            'sarcasm': False,
            'mixed': False
        },
        {
            'review': 'Terrible quality, broke fast.',
            'vader': 'negative',
            'roberta': 'negative',
            'sarcasm': False,
            'mixed': False
        },
        {
            'review': 'Okay for the price.',
            'vader': 'positive',
            'roberta': 'neutral',
            'sarcasm': False,
            'mixed': True
        },
        {
            'review': 'Great product! Only 1 star.',
            'vader': 'positive',
            'roberta': 'positive',
            'sarcasm': True,
            'mixed': False
        },
        {
            'review': 'Not bad, would buy again.',
            'vader': 'negative',
            'roberta': 'positive',
            'sarcasm': False,
            'mixed': True
        },
    ]

    roberta_counts = {
        'positive': 3,
        'neutral': 1,
        'negative': 1
    }
    vader_counts = {
        'positive': 3,
        'neutral': 0,
        'negative': 2
    }

    session['last_results'] = {
        'total': 5,
        'roberta_counts': roberta_counts,
        'vader_counts': vader_counts
    }
    session['results_detail'] = results

    top_keywords, top_complaints = (
        extract_keywords(results)
    )

    return render_template(
        'results.html',
        results=results,
        roberta_counts=roberta_counts,
        vader_counts=vader_counts,
        total=5,
        top_keywords=top_keywords,
        top_complaints=top_complaints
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
        reviews=[]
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

    # Get reviews with optional filter
    if filter_sentiment == 'all':
        reviews = db.execute(
            '''SELECT * FROM reviews
               WHERE product_id = ?
               ORDER BY id DESC''',
            (product_id,)
        ).fetchall()
    else:
        reviews = db.execute(
            '''SELECT * FROM reviews
               WHERE product_id = ?
               AND roberta_sentiment = ?
               ORDER BY id DESC''',
            (product_id, filter_sentiment)
        ).fetchall()

    db.close()

    return render_template(
        'customer.html',
        products=products,
        selected_product=product,
        reviews=reviews,
        filter_sentiment=filter_sentiment
    )