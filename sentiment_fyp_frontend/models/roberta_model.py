# =================================================
# models/roberta_model.py
# Loads YOUR fine-tuned model IN-PROCESS (no API).
# Model: Config.MODEL_PATH (dinnifrisya/sentiment-fyp-roberta)
#
# Text cleaning MATCHES the training pipeline so
# predictions are consistent with the reported
# evaluation results.
# =================================================

import sys
import traceback
from transformers import pipeline
from config import Config
from models.text_utils import clean_text

# Fine-tuning does NOT change the tokenizer, so we load the
# tokenizer from the ORIGINAL base model. Its files are the
# older, widely-compatible format (vocab.json + merges.txt),
# which avoids the "untagged enum ModelWrapper" error caused
# by the newer tokenizer.json in the fine-tuned repo not being
# readable by the transformers version on the server.
BASE_TOKENIZER = 'cardiffnlp/twitter-roberta-base-sentiment'

# Model may output either 'LABEL_0/1/2' or the class
# names directly. Keys are lowercase so lookups are
# case-insensitive.
LABEL_MAP = {
    'label_0': 'negative',
    'label_1': 'neutral',
    'label_2': 'positive',
    'negative': 'negative',
    'neutral': 'neutral',
    'positive': 'positive'
}

_classifier = None
_load_failed = False


class RobertaUnavailableError(Exception):
    """Raised when RoBERTa is unavailable for inference."""


def _log(msg):
    # Print to stderr with flush so it always shows up
    # in the Hugging Face Space logs.
    print(f">>> [roberta] {msg}", file=sys.stderr, flush=True)


def _get_classifier():
    global _classifier, _load_failed
    if _classifier is None and not _load_failed:
        try:
            _log(f"Loading model: {Config.MODEL_PATH}")
            _log(f"Loading tokenizer: {BASE_TOKENIZER}")
            _classifier = pipeline(
                task='text-classification',
                model=Config.MODEL_PATH,
                tokenizer=BASE_TOKENIZER
            )
            _log("Model loaded successfully.")
        except Exception as e:
            _load_failed = True
            _log(f"MODEL LOAD FAILED: {e}")
            traceback.print_exc()
    return _classifier


def analyze_roberta(reviews):
    cleaned = [clean_text(r) for r in reviews]

    classifier = _get_classifier()
    if classifier is None:
        _log("Model unavailable for inference.")
        raise RobertaUnavailableError(
            "RoBERTa model is temporarily unavailable."
        )

    try:
        preds = classifier(
            cleaned,
            truncation=True,
            padding='max_length',
            max_length=128,
            batch_size=8
        )
        return [
            LABEL_MAP.get(p['label'].lower(), 'neutral')
            for p in preds
        ]
    except Exception as e:
        _log(f"INFERENCE FAILED: {e}")
        traceback.print_exc()
        raise RobertaUnavailableError(
            "RoBERTa inference failed."
        ) from e
