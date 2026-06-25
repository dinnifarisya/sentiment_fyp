# =================================================
# config.py
# Project configuration settings
# =================================================
# This file stores all settings in one place.
# If we need to change something like the database
# path or secret key, we only change it here.
# =================================================

import os

class Config:
    # Secret key — used to encrypt user sessions
    # Never share this key publicly
    SECRET_KEY = 'sentiment-fyp-secret-key-2026'

    # Database location
    # os.path.abspath gets the full path
    # os.path.dirname gets the folder of this file
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    DATABASE = os.path.join(BASE_DIR, 'database', 'sentiment.db')

    # Upload folder for CSV files
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')

    # Maximum file size: 100MB
    MAX_CONTENT_LENGTH = 100 * 1024 * 1024

    # Allowed file types for upload
    ALLOWED_EXTENSIONS = {'csv', 'xlsx'}

# =================================================
# Model path
# Points to your fine-tuned model on HF Hub
# =================================================
    MODEL_PATH = 'dinnifrisya/sentiment-fyp-roberta'