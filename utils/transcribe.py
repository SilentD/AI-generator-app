# utils/transcribe.py
from config.settings import GROQ_WHISPER_MODEL, MAX_AUDIO_MB, get_groq_key

def transcribe_audio(file_bytes: bytes, filename: str):
    """
    Returns: (transcript_text, error_or_None)
    Never raises - app must never crash on audio.
    """
    if not file_bytes:
        return "", "No audio file received."

    size_mb = len(file_bytes) / (1024 * 1024)
    if size_mb > MAX_AUDIO_MB:
        return "", f"Audio too large ({size_mb:.1f}MB). Max {MAX_AUDIO_MB}MB."

    api_key = get_groq_key()
    if not api_key:
        return "", "No GROQ_API_KEY set. Paste the transcript manually instead."

    try:
        from groq import Groq
        client = Groq(api_key=api_key)
        result = client.audio.transcriptions.create(
            model=GROQ_WHISPER_MODEL,
            file=(filename, file_bytes),
            response_format="text",
        )
        text = str(result).strip()
        if not text:
            return "", "Transcription returned empty text. Try a clearer recording."
        return text, None
    except Exception as e:
        return "", f"Transcription failed: {e}. Paste the transcript manually instead."