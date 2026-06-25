# =================================================
# models/vader_model.py
# VADER Sentiment Analysis
# =================================================

from vaderSentiment.vaderSentiment import (
    SentimentIntensityAnalyzer
)

# Initialize once when module loads
analyzer = SentimentIntensityAnalyzer()

def analyze_vader(reviews):
    results = []
    for review in reviews:
        scores = analyzer.polarity_scores(
            str(review)
        )
        compound = scores['compound']

        if compound >= 0.05:
            results.append('positive')
        elif compound <= -0.05:
            results.append('negative')
        else:
            results.append('neutral')

    return results