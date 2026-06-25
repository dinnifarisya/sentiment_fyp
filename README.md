# Sentiment Analysis Web App (FYP)

A Flask web application for analysing customer review sentiment. It combines a
fine-tuned **RoBERTa** transformer model with the lexicon-based **VADER**
analyser, and lets users upload review files (CSV/XLSX), view results on a
dashboard, and manage their analyses through user accounts.

## Features

- User registration, login, and sessions (Flask-Login)
- Upload CSV/XLSX files of reviews for batch sentiment analysis
- Fine-tuned RoBERTa model + VADER sentiment scoring
- Results dashboard with saved analysis history
- SQLite database for users and stored results

## Tech Stack

- **Backend:** Flask 3, Flask-Login
- **ML:** PyTorch, Hugging Face Transformers, vaderSentiment
- **Data:** pandas, numpy, openpyxl
- **Database:** SQLite

## Project Structure

```
sentiment_fyp/
├── app.py              # Flask entry point
├── config.py           # App configuration
├── requirements.txt    # Python dependencies
├── Dockerfile          # Container build
├── database/           # DB init + SQLite file (generated)
├── models/             # RoBERTa + VADER model wrappers
├── routes/             # Auth, main, dashboard blueprints
├── templates/          # Jinja2 HTML templates
├── static/             # CSS / JS assets
└── uploads/            # Uploaded files (generated at runtime)
```

## Setup

```bash
cd sentiment_fyp

# Create and activate a virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS/Linux

# Install dependencies
pip install -r requirements.txt

# Run the app
python app.py
```

Then open http://localhost:7860 in your browser.

## Model

The fine-tuned RoBERTa model is **not stored in this repository** because of its
size. It is loaded automatically from the Hugging Face Hub at runtime:

```
dinnifrisya/sentiment-fyp-roberta
```

(See `MODEL_PATH` in `config.py`.)

## Notes

- The `uploads/` folder and `database/sentiment.db` are created automatically
  when the app runs.
- Large model files (`*.safetensors`) are excluded via `.gitignore`.
