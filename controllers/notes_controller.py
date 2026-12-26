# controllers/note_controller.py
from utils.safellm import sanitize_note, validate_actions
from utils.groq_client import extract_with_groq
from models.note_model import save_note
from models.action_model import save_action
from utils.audit import log_note_create, log_note_process, log_note_blocked, log_action_create

def process_note(owner_id, raw_text, source_type, title="Untitled note"):
    clean_text, warnings, blocked, reason = sanitize_note(raw_text)
    if blocked:
        log_note_blocked(owner_id, reason)  # <-- ADD
        return None, [], warnings, reason

    result, err = extract_with_groq(clean_text)
    if err:
        return None, [], warnings, err

    actions, dropped = validate_actions(result.get("actions", []), clean_text)
    if dropped > 0:
        warnings.append(f"Dropped {dropped} invalid action(s) from AI output.")

    summary = str(result.get("summary", "")).strip() or "No summary."
    note = save_note(owner_id, title, clean_text, summary, source_type)
    saved = save_actions(owner_id, note["_id"], actions)

    log_note_create(owner_id, str(note["_id"]), title, source_type)  # <-- ADD
    log_note_process(owner_id, str(note["_id"]), len(saved), len(warnings))  # <-- ADD
    for s in saved:
        log_action_create(owner_id, str(s.get("_id", "")), str(note["_id"]), s["text"])  # <-- ADD

    return note, saved, warnings, None
