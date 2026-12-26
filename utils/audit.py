# utils/audit_logger.py
#
# RULE: Append-only. No update_one, no delete_one, no find without owner_id.
# RULE: Never log passwords, tokens, secrets, or full emails in detail fields.
# RULE: Audit must never crash the app - if audit fails, log to console and continue.

from datetime import datetime, timezone
from config.db_config import get_db

def _audit():
    return get_db()["audit_logs"]

def _now():
    return datetime.now(timezone.utc)

def _safe_str(value) -> str:
    """Strip secrets from values before logging."""
    if value is None:
        return ""
    s = str(value)
    # Never log long blobs, tokens, or full text - truncate
    if len(s) > 200:
        s = s[:200] + "...[truncated]"
    # Never log anything that looks like a key
    if "gsk_" in s or "sk-" in s:
        return "[REDACTED_SECRET]"
    return s

def _safe_metadata(metadata: dict | None) -> dict:
    """Remove secret keys from metadata."""
    if not metadata:
        return {}
    blocked = {"password", "token", "secret", "api_key", "gsk", "auth", "email"}
    out = {}
    for k, v in metadata.items():
        if k.lower() in blocked:
            continue
        out[k] = _safe_str(v)
    return out

def log_event(
    user_id: str | None,
    action: str,
    entity_type: str = "",
    entity_id: str | None = None,
    old_value: str | dict | None = None,
    new_value: str | dict | None = None,
    metadata: dict | None = None,
) -> bool:
    """
    Write one audit entry. Returns True if written, False if failed (never raises).
    """
    try:
        doc = {
            "user_id": str(user_id) if user_id else "anonymous",
            "action": action,
            "entity_type": entity_type or "",
            "entity_id": str(entity_id) if entity_id else "",
            "old_value": _safe_str(old_value),
            "new_value": _safe_str(new_value),
            "metadata": _safe_metadata(metadata),
            "created_at": _now(),
        }
        _audit().insert_one(doc)
        return True
    except Exception as e:
        print(f"[audit] failed to log {action}: {e}")
        return False

# ============ AUTH - unchanged ============
def log_signup(user_id: str):
    return log_event(user_id, "user.signup", "user", user_id)

def log_login(user_id: str):
    return log_event(user_id, "auth.login", "user", user_id)

def log_login_failed(email: str):
    domain = email.split("@")[-1] if "@" in email else "unknown"
    return log_event(None, "auth.login_failed", "user", None, metadata={"domain": domain})

def log_logout(user_id: str):
    return log_event(user_id, "auth.logout", "user", user_id)

def log_rate_limit_blocked(user_id: str | None, key: str):
    return log_event(user_id, "security.rate_limit_blocked", "rate_limit", None, metadata={"key": key})

# ============ NOTES - NEW ============
def log_note_create(user_id: str, note_id: str, title: str, source_type: str):
    return log_event(user_id, "note.create", "note", note_id,
        new_value=title, metadata={"source_type": source_type})

def log_note_process(user_id: str, note_id: str, action_count: int, warnings: int):
    return log_event(user_id, "note.process_ai", "note", note_id,
        metadata={"actions_extracted": str(action_count), "warnings": str(warnings)})

def log_note_blocked(user_id: str, reason: str):
    # Do NOT log the blocked text itself - it may contain injection / PII
    return log_event(user_id, "note.blocked", "note", None, metadata={"reason": _safe_str(reason)[:100]})

# ============ ACTIONS - NEW (replaces list/item) ============
def log_action_create(user_id: str, action_id: str, note_id: str, text: str):
    return log_event(user_id, "action.create", "action", action_id,
        new_value=text, metadata={"note_id": str(note_id)})

def log_action_toggle(user_id: str, action_id: str, old_status: str, new_status: str):
    return log_event(user_id, "action.toggle", "action", action_id,
        old_value=old_status, new_value=new_status)

def log_action_delete(user_id: str, action_id: str, text: str):
    return log_event(user_id, "action.delete", "action", action_id, old_value=text)

def log_action_clear_completed(user_id: str, count: int):
    return log_event(user_id, "action.clear_completed", "action", None,
        metadata={"cleared_count": str(count)})

# ============ CHAT / RAG - NEW ============
def log_chat_ask(user_id: str, chat_id: str, question: str, source_count: int):
    # Log only first 100 chars of question, never full answer (may contain PII)
    return log_event(user_id, "chat.ask", "chat", chat_id,
        new_value=question[:100], metadata={"sources_used": str(source_count)})

def log_chat_no_result(user_id: str, chat_id: str):
    return log_event(user_id, "chat.no_result", "chat", chat_id,
        new_value="No matching notes")

# ============ LEGACY aliases - so old To-Do code doesn't break ============
def log_list_create(user_id, list_id, list_name):
    return log_note_create(user_id, list_id, list_name, "legacy_list")

def log_item_create(user_id, item_id, list_id, text):
    return log_action_create(user_id, item_id, list_id, text)

def log_item_toggle(user_id, item_id, old_done, new_done):
    return log_action_toggle(user_id, item_id, "done" if old_done else "open", "done" if new_done else "open")

def log_item_delete(user_id, item_id, text):
    return log_action_delete(user_id, item_id, text)

# ============ READ - Owner only ============
def get_audit_logs(user_id: str, limit: int = 100) -> list[dict]:
    """Return audit logs for ONE user only. NEVER return all users' logs."""
    try:
        cursor = _audit().find({"user_id": str(user_id)}).sort("created_at", -1).limit(limit)
        out = []
        for d in cursor:
            d["_id"] = str(d["_id"])
            out.append(d)
        return out
    except Exception as e:
        print(f"[audit] read failed: {e}")
        return []

def get_audit_count(user_id: str) -> int:
    try:
        return _audit().count_documents({"user_id": str(user_id)})
    except Exception:
        return 0