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

# --- RAG: Ask My Notes ---
RAG_SYSTEM_PROMPT = """You are an assistant that answers ONLY from the user's notes provided below.
Rules:
- Use ONLY the notes. Do not use outside knowledge.
- If the answer is not in the notes, say exactly: "I don't have that in your notes."
- Never invent owner, date, or task.
- Cite sources like [Note 1], [Note 2] after each fact.
- Keep answer to 2-4 sentences, then list sources.
"""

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
        resp = client.chat.completions.create(
            model=GROQ_MODEL,
            temperature=0.0,  # RAG must be factual, 0 temp
            messages=[
                {"role": "system", "content": RAG_SYSTEM_PROMPT},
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