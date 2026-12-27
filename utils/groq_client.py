# utils/groq_client.py
import json
import streamlit as st
from config.settings import get_groq_key


def ask_with_groq(question: str, notes: list):
    """notes: list of dicts with title/summary/raw_text. Returns (answer, error)"""
    from config.settings import get_groq_key
    api_key = get_groq_key()
    if not api_key:
        return None, "No GROQ_API_KEY set."

    context = ""
    for i, n in enumerate(notes, 1):
        context += f"\n[Note {i}] Title: {n.get('title','')}\nSummary: {n.get('summary','')}\nText: {n.get('raw_text','')[:2000]}\n"

    try:
        from groq import Groq
        client = Groq(api_key=api_key)
        prompt = str(st.secrets.get("RAG_SYSTEM_PROMPT"))
        resp = client.chat.completions.create(
            model=st.secrets["GROQ_MODEL"],
            temperature=0.0,  # RAG must be factual, 0 temp
            messages=[
                {"role": "system", "content": prompt},
                {"role": "user", "content": f"NOTES:\n{context}\n\nQUESTION: {question}\nAnswer only from notes above."},
            ],
        )
        return resp.choices[0].message.content.strip(), None
    except Exception as e:
        return None, f"Ask failed: {e}"

def extract_with_groq(clean_text: str):
    """
    Returns (result_dict, error_or_None)
    result_dict: {"summary": str, "actions": [...]}
    """
    api_key = get_groq_key()
    if not api_key:
        return None, "No GROQ_API_KEY set. Add it to .streamlit/secrets.toml"

    try:
        from groq import Groq
        client = Groq(api_key=api_key)
        prompt = str(st.secrets.get("SYSTEM_PROMPT"))
        resp = client.chat.completions.create(
            model=st.secrets["GROQ_MODEL"],
            temperature=st.secrets["GROQ_TEMPERATURE"],
            messages=[
                {"role": "system", "content": prompt},
                {"role": "user", "content": clean_text},
            ],
            response_format={"type": "json_object"},
        )
        raw = resp.choices[0].message.content.strip()
        # Groq sometimes wraps in ```json - strip it
        if raw.startswith("```"):
            raw = raw.strip("`").strip()
            if raw.startswith("json"):
                raw = raw[4:].strip()
        data = json.loads(raw)
        if not isinstance(data, dict) or "actions" not in data:
            return None, "LLM returned unexpected JSON shape."
        return data, None
    except Exception as e:
        return None, f"Groq call failed: {e}"