# models/chat_model.py
from datetime import datetime, timezone
from config.db_config import get_db

def save_chat(owner_id, question, answer, source_titles: list):
    """Append-only. One doc per Q&A turn. Never update."""
    try:
        db = get_db()
        doc = {
            "owner_id": str(owner_id),
            "question": str(question)[:1000],
            "answer": str(answer)[:4000],
            "sources": source_titles,  # ["Meeting - 26 Dec", ...] titles only, not full text
            "created_at": datetime.now(timezone.utc),
        }
        res = db.chats.insert_one(doc)
        doc["_id"] = res.inserted_id
        return doc
    except Exception as e:
        print(f"[chat] save failed: {e}")
        return None

def get_chats(owner_id, limit=20):
    """Owner-filtered only. Newest first, then reverse for display."""
    try:
        db = get_db()
        rows = list(db.chats.find({"owner_id": str(owner_id)}).sort("created_at", -1).limit(limit))
        rows.reverse()  # oldest -> newest for chat display
        for r in rows:
            r["_id"] = str(r["_id"])
        return rows
    except Exception as e:
        print(f"[chat] read failed: {e}")
        return []

def clear_chats(owner_id):
    """
    Append-only rule: we do NOT delete. We insert a 'cleared' marker?
    For chat UX, delete is expected - but audit rule says no delete.
    Compromise: keep this for Sprint 5 only if Dr Govender approves.
    For now, do NOT call this - hide Clear button in UI.
    """
    raise NotImplementedError("Chat is append-only. Do not delete history.")