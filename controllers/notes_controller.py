# controllers/note_controller.py
from utils.safellm import sanitize_note, validate_actions
from utils.groq_client import extract_with_groq
from models.note_model import save_note
from models.action_model import save_action

def process_note(owner_id, raw_text, source_type, title="Untitled note"):
    """
    Full pipeline: Gate -> Groq -> Validate -> Save
    Returns (note_doc, actions, warnings, error_or_None)
    """
    clean_text, warnings, blocked, reason = sanitize_note(raw_text)
    if blocked:
        return None, [], warnings, reason

    result, err = extract_with_groq(clean_text)
    if err:
        return None, [], warnings, err

    actions, dropped = validate_actions(result.get("actions", []), clean_text)
    if dropped > 0:
        warnings.append(f"Dropped {dropped} invalid action(s) from AI output.")

    summary = str(result.get("summary", "")).strip() or "No summary."
    note = save_note(owner_id, title, clean_text, summary, source_type)
    saved = save_action(owner_id, note["_id"], actions)
    return note, saved, warnings, None