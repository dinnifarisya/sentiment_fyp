# =================================================
# models/roberta_model.py
# Uses HF Inference API with YOUR fine-tuned model
# dinnifrisya/sentiment-fyp-roberta
# =================================================

import requests
import re

API_URL = (
    "https://api-inference.huggingface.co"
    "/models/dinnifrisya/sentiment-fyp-roberta"
)

LABEL_MAP = {
    'LABEL_0': 'negative',
    'LABEL_1': 'neutral',
    'LABEL_2': 'positive',
    'negative': 'negative',
    'neutral': 'neutral',
    'positive': 'positive'
}

def clean_text(text):
    text = str(text)
    text = re.sub(r'<.*?>', ' ', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()

def analyze_roberta(reviews):
    cleaned = [clean_text(r) for r in reviews]
    results = []

    for i in range(0, len(cleaned), 5):
        batch = cleaned[i:i + 5]
        try:
            response = requests.post(
                API_URL,
                json={"inputs": batch},
                timeout=30
            )

            if response.status_code == 200:
                data = response.json()
                for item in data:
                    if isinstance(item, list):
                        best = max(
                            item,
                            key=lambda x: x['score']
                        )
                        raw = best['label']
                    elif isinstance(item, dict):
                        raw = item.get(
                            'label', 'neutral'
                        )
                    else:
                        raw = 'neutral'
                    label = LABEL_MAP.get(
                        raw.lower(), 'neutral'
                    )
                    results.append(label)

            else:
                print(f"API status: {response.status_code}")
                from models.vader_model import (
                    analyze_vader
                )
                results.extend(analyze_vader(batch))

        except Exception as e:
            print(f"API error: {e}")
            from models.vader_model import analyze_vader
            results.extend(analyze_vader(batch))

    return results