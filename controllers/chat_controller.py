# controllers/ask_controller.py
from models.note_model import search_note
from models.chat_model import save_chat
from utils.groq_client import ask_with_groq
from utils.audit import log_chat_ask, log_chat_no_result

def ask_my_notes(owner_id, question: str):
    q = (question or "").strip()
    if not q:
        return None, [], "Ask a question first."
    if len(q) < 3:
        return None, [], "Question too short."

    notes = search_note(owner_id, q, limit=3)
    if not notes:
        answer = "I don't have that in your notes."
        chat = save_chat(owner_id, q, answer, [])
        if chat:
            log_chat_no_result(owner_id, str(chat["_id"]))
        return answer, [], None

    answer, err = ask_with_groq(q, notes)
    if err:
        return None, [], err

    sources = []
    titles = []
    for i, n in enumerate(notes, 1):
        title = n.get("title", "Untitled")
        titles.append(title)
        sources.append({
            "label": f"Note {i}",
            "title": title,
            "summary": n.get("summary", ""),
            "source_type": n.get("source_type", ""),
            "created_at": str(n.get("created_at", ""))[:10],
        })

    chat = save_chat(owner_id, q, answer, titles)
    if chat:
        log_chat_ask(owner_id, str(chat["_id"]), q, len(sources))

    return answer, sources, None