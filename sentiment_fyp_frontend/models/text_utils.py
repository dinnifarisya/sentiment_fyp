# =================================================
# models/text_utils.py
# Shared NLP preprocessing for training and inference
# =================================================
# Pipeline stages (FR-02):
#   1. Noise removal  — HTML, URLs, punctuation, digits
#   2. Normalization  — lowercasing, whitespace trim
#   3. Tokenization   — word splitting (keyword path)
#   4. Stop-word removal — keyword/summary path only
#
# RoBERTa applies subword tokenization internally via
# the Hugging Face tokenizer during model inference.
# Stop-words are NOT removed before classification
# because that would change model input quality.
# =================================================

import re

STOP_WORDS = {
    'the', 'a', 'an', 'is', 'it', 'its', 'was', 'and',
    'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of',
    'with', 'this', 'that', 'my', 'i', 'have', 'not',
    'be', 'are', 'very', 'so', 'they', 'just', 'get',
    'got', 'had', 'has', 'did', 'do', 'would', 'could',
    'will', 'can', 'no', 'from', 'as', 'me', 'we',
    'our', 'your', 'also', 'been', 'being', 'about',
}


def clean_text(text):
    """Noise removal + normalization (matches training notebook)."""
    text = str(text)
    text = re.sub(r'<.*?>', '', text)
    text = re.sub(r'http\S+', '', text)
    text = re.sub(r'[^a-zA-Z\s]', '', text)
    text = text.lower().strip()
    return text


def preprocess_text(text):
    """Main inference preprocessor before sentiment models."""
    return clean_text(text)


def tokenize_words(text):
    """Simple word tokenization for keyword extraction."""
    return re.findall(
        r'\b[a-z]{4,}\b',
        preprocess_text(text)
    )


def remove_stopwords(words):
    """Remove common English stop-words from a token list."""
    return [w for w in words if w not in STOP_WORDS]


def preprocess_for_keywords(text):
    """Full keyword pipeline: clean → tokenize → stop-word removal."""
    return remove_stopwords(tokenize_words(text))
