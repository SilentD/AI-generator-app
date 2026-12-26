# config/settings.py
import os

# --- Groq ---
GROQ_MODEL = "llama-3.3-70b-versatile"
GROQ_WHISPER_MODEL = "whisper-large-v3"
GROQ_TEMPERATURE = 0.1

# --- Limits ---
MAX_NOTE_CHARS = 8000
MAX_AUDIO_MB = 25
MAX_PDF_PAGES = 20

# --- File types ---
TEXT_EXTS = [".txt"]
DOC_EXTS = [".pdf", ".docx", ".txt"]
IMAGE_EXTS = [".png", ".jpg", ".jpeg"]
AUDIO_EXTS = [".mp3", ".wav", ".m4a", ".ogg", ".mp4"]
ALL_UPLOAD_EXTS = DOC_EXTS + IMAGE_EXTS + AUDIO_EXTS

def get_groq_key():
    # Streamlit Secrets first, env second - never hardcode
    try:
        import streamlit as st
        if "GROQ_API_KEY" in st.secrets:
            return st.secrets["GROQ_API_KEY"]
    except Exception:
        pass
    return os.getenv("GROQ_API_KEY", "")

def get_mongo_uri():
    try:
        import streamlit as st
        if "MONGO_URI" in st.secrets:
            return st.secrets["MONGO_URI"]
    except Exception:
        pass
    return os.getenv("MONGO_URI", "")