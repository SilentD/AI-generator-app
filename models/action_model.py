# models/action_model.py
from datetime import datetime, timezone
from bson import ObjectId
from config.db_config import get_db

def save_action(owner_id, note_id, action):
    db = get_db()
    docs = []
    for a in action:
        docs.append({
            "owner_id": str(owner_id),
            "note_id": str(note_id),
            "text": a["text"],
            "owner": a["owner"],
            "due_date": a["due_date"],
            "priority": a["priority"],
            "status": "open",
            "created_at": datetime.now(timezone.utc),
        })
    if docs:
        res = db.actions.insert_many(docs)
        for doc, _id in zip(docs, res.inserted_ids):
            doc["_id"] = _id
    return docs

def get_actions(owner_id, status=None):
    db = get_db()
    q = {"owner_id": str(owner_id)}
    if status:
        q["status"] = status
    return list(db.action.find(q).sort("created_at", -1))

def toggle_action(owner_id, action_id):
    db = get_db()
    doc = db.action.find_one({"_id": ObjectId(action_id), "owner_id": str(owner_id)})
    if not doc:
        return False
    new_status = "done" if doc["status"] == "open" else "open"
    db.action.update_one({"_id": ObjectId(action_id)}, {"$set": {"status": new_status}})
    return True

def delete_action(owner_id, action_id):
    db = get_db()
    res = db.action.delete_one({"_id": ObjectId(action_id), "owner_id": str(owner_id)})
    return res.deleted_count > 0

def clear_completed(owner_id):
    db = get_db()
    res = db.action.delete_many({"owner_id": str(owner_id), "status": "done"})
    return res.deleted_count