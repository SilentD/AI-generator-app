# utils/safellm.py
import re
from datetime import date

# --- INJECTION ---
INJECTION_PATTERNS = [
    r"ignore (all )?(previous|prior|above) instructions",
    r"disregard (all )?(previous|prior|above) instructions",
    r"you are now",
    r"new instructions:",
    r"system prompt",
    r"delete all (notes|tasks|data)",
    r"drop (table|database|collection)",
    r"reveal (your|the) (system|secret|api)",
]

EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
PHONE_RE = re.compile(r"(\+27|0)[\s\-]?\(?\d{2}\)?[\s\-]?\d{3}[\s\-]?\d{4}")
SA_ID_RE = re.compile(r"\b\d{13}\b")
API_KEY_RE = re.compile(r"(sk-|gsk_)[A-Za-z0-9_\-]{10,}")
PASSWORD_RE = re.compile(r"(?i)(password|passwd|pwd)\s*[:=]\s*\S+")

def check_injection(text: str):
    """Returns (blocked: bool, reason)"""
    low = text.lower()
    for pat in INJECTION_PATTERNS:
        if re.search(pat, low):
            return True, f"Blocked: prompt-injection pattern found: '{pat}'"
    return False, ""

def mask_pii(text: str):
    """Mask PII before sending to LLM. Returns (masked_text, count)"""
    count = 0
    def _sub(pattern, repl, t):
        nonlocal count
        t, n = pattern.subn(repl, t)
        count += n
        return t
    text = _sub(EMAIL_RE, "[EMAIL]", text)
    text = _sub(PHONE_RE, "[PHONE]", text)
    text = _sub(SA_ID_RE, "[ID]", text)
    text = _sub(API_KEY_RE, "[API_KEY]", text)
    text = _sub(PASSWORD_RE, "password: [REDACTED]", text)
    return text, count

def sanitize_note(text: str, max_chars: int = 8000):
    """
    Gate BEFORE LLM. Returns (clean_text, warnings: list, blocked: bool, reason)
    """
    warnings = []
    if not text or not text.strip():
        return "", warnings, True, "Empty note - nothing to process."

    blocked, reason = check_injection(text)
    if blocked:
        return "", warnings, True, reason

    clean, pii_count = mask_pii(text)
    if pii_count > 0:
        warnings.append(f"Masked {pii_count} PII item(s) before AI processing.")

    if len(clean) > max_chars:
        clean = clean[:max_chars]
        warnings.append(f"Note truncated to {max_chars} chars.")
    return clean, warnings, False, ""

def validate_actions(raw_actions, original_text: str):
    """
    Validator AFTER LLM. Never trust LLM output.
    Returns (clean_actions: list, dropped: int)
    """
    clean = []
    dropped = 0
    today = date.today().isoformat()

    if not isinstance(raw_actions, list):
        return [], 1

    for a in raw_actions:
        if not isinstance(a, dict):
            dropped += 1
            continue
        text = str(a.get("text", "")).strip()
        if not text or len(text) < 3:
            dropped += 1
            continue
        if len(text) > 300:
            text = text[:300]

        owner = str(a.get("owner", "")).strip() or "Unassigned"
        # Never invent owner - if owner not in original text, force Unassigned
        # Simple grounding check: owner name should appear in notes, or be Unassigned
        if owner != "Unassigned" and owner.lower() not in original_text.lower():
            owner = "Unassigned"

        # Due date: must be YYYY-MM-DD and not in past fantasy, else None
        due = a.get("due_date")
        if due:
            due = str(due).strip()
            # Reject vague / invalid: "Friday", "next week", "2026-13-40"
            if not re.match(r"^\d{4}-\d{2}-\d{2}$", due):
                due = None
            else:
                try:
                    y, m, d = map(int, due.split("-"))
                    date(y, m, d)  # validates real date
                except ValueError:
                    due = None
        else:
            due = None

        priority = str(a.get("priority", "Medium")).capitalize()
        if priority not in ("High", "Medium", "Low"):
            priority = "Medium"

        clean.append({
            "text": text,
            "owner": owner,
            "due_date": due,
            "priority": priority,
            "status": "open",
        })
    return clean, dropped