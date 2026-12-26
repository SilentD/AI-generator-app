# utils/groq_client.py
import json
from config.settings import GROQ_MODEL, GROQ_TEMPERATURE, get_groq_key

SYSTEM_PROMPT = """You are an organiser assistant. Extract ONLY what is in the notes.
Rules:
- NEVER invent an owner, date, or task.
- If owner is not stated, use "Unassigned".
- If due date is not an exact date in YYYY-MM-DD, use null. "Friday", "next week", "soon" -> null.
- If there are no actions, return empty actions list.
- Summary: 1-2 sentences, only facts from notes.
- Priority: High if urgent/deadline, Low if someday, else Medium.
Return STRICT JSON ONLY, no markdown, no extra text:
{"summary": "...", "actions": [{"text": "...", "owner": "...", "due_date": "YYYY-MM-DD or null", "priority": "High|Medium|Low"}]}
"""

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
        resp = client.chat.completions.create(
            model=GROQ_MODEL,
            temperature=GROQ_TEMPERATURE,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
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