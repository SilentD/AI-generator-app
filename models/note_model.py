# models/note_model.py
from datetime import datetime, timezone
from bson import ObjectId
from config.db_config import get_db

def save_note(owner_id, title, raw_text, summary, source_type):
    db = get_db()
    doc = {
        "owner_id": str(owner_id),
        "title": title[:120],
        "raw_text": raw_text,
        "summary": summary,
        "source_type": source_type,
        "created_at": datetime.now(timezone.utc),
    }
    res = db.note.insert_one(doc)
    doc["_id"] = res.inserted_id
    return doc

def get_note(owner_id, limit=20):
    db = get_db()
    return list(db.note.find({"owner_id": str(owner_id)}).sort("created_at", -1).limit(limit))

def search_note(owner_id, query, limit=3):
    """RAG retrieval: owner-filtered, NEVER cross-user."""
    db = get_db()
    if not query.strip():
        return []
    # $text search - requires text index from ensure_indexes()
    try:
        cur = db.note.find(
            {"owner_id": str(owner_id), "$text": {"$search": query}},
            {"score": {"$meta": "textScore"}}
        ).sort([("score", {"$meta": "textScore"})]).limit(limit)
        return list(cur)
    except Exception:
        # Fallback: regex if text index missing
        return list(db.note.find(
            {"owner_id": str(owner_id), "raw_text": {"$regex": query, "$options": "i"}}
        ).limit(limit))