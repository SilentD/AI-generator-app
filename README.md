
# SafeNotes AI Organiser — The Problem Crushers

> Paste messy notes, voice notes, PDFs, images. SafeLLM + Groq turns them into actions. Ask your notes anything — answers only from YOUR notes.

**Live App:** https://safetaskorganiser.streamlit.app
**Demo Video (3 min):** https://youtu.be/...
**Repo:** https://github.com/The-Problem-Crushers/ai-organiser

---

## 1. What problem does this solve? (Brief Q1)

Students and teams lose tasks in messy places: WhatsApp voice notes, handwritten screenshots, long meeting notes, PDFs.

Existing tools fail in 3 ways:
1. **Manual to-do apps** make you retype everything.
2. **Raw LLM apps** hallucinate dates/owners and leak data to the model.
3. **Shared docs** let anyone see your tasks.

SafeNotes fixes all three: upload anything → AI extracts actions safely → actions are private to you → you can ask your notes and get grounded answers with citations.

**Value Proposition:**
> Most to-do apps are either private but forget your data, or saved but shared with everyone. Ours is both:
> your lists are private to your account, and persisted in MongoDB, so they follow you across devices and survive logout.

---

## 2. How does it work? Architecture (Brief Q2)

Login (bcrypt + session)
  ↓
Upload: .txt / .pdf / .docx / image / .mp3 / .wav / .m4a / pasted text
  ↓
[EXTRACT] pypdf / python-docx / pytesseract OCR / Groq Whisper
  ↓
[SafeLLM GATE] sanitize → PII mask → injection block → 8000 char limit
  ↓
[Groq LLM] llama-3.3-70b, temp 0.1, strict JSON: summary + actions[]
  ↓
[SafeLLM VALIDATE] drop fake actions, force Unassigned / None if not in notes
  ↓
[STORE] MongoDB — notes + actions + chats, all with owner_id
  ↓
[ACTIONS] Board + Plan My Day
[RAG] Ask My Notes — retrieve owner-filtered → answer temp 0.0 → cite sources
[AUDIT] Append-only audit_logs, never crash app

| Layer | Files |
|---|---|
| Auth | `config/db_config.py`, `models/user_model.py`, `controllers/auth_controller.py`, `utils/security.py` |
| Extract | `utils/extractor.py`, `utils/transcribe.py` |
| SafeLLM | `utils/safellm.py`, `utils/groq_client.py` |
| Models | `models/note_model.py`, `models/action_model.py`, `models/chat_model.py` |
| Controllers | `controllers/note_controller.py`, `controllers/action_controller.py`, `controllers/chat_controller.py` |
| Audit | `utils/audit_logger.py` |
| UI | `app.py` — 3 tabs: Add Notes / Actions / Ask My Notes |

---

## 3. How do you prevent hallucination? (Brief Q3 — Safety)

We do **not trust the LLM**. Three layers:

**Before LLM — Gate (`sanitize_note`):**
- PII mask: email → `[EMAIL]`, SA phone → `[PHONE]`, 13-digit ID → `[ID]`, `gsk_` / `sk-` → `[API_KEY]`
- Injection block: `ignore previous instructions`, `delete all notes`, `reveal system prompt`, `drop table` → blocked, 0 saved, audit `note.blocked`
- Truncate to 8000 chars

**LLM Prompt — Constrain:**
- System prompt: “Extract ONLY what is in notes. NEVER invent owner/date/task.”
- `temperature = 0.1` for extraction, `0.0` for RAG
- `response_format = {"type": "json_object"}` — strict JSON only

**After LLM — Validator (`validate_actions`):**
- Owner grounding: if owner name not in original text → `Unassigned`
- Date grounding: if due_date not `YYYY-MM-DD` real date → `None`. “Friday”, “next week”, “soon” → `None`
- Drop actions with <3 chars, >300 chars truncated
- Drop non-dict / malformed actions, count dropped

**Test proof:**

Input: "Thabo, book venue, no date yet."
LLM might return: due_date = "2026-12-30"
Validator returns: due_date = None



## 4. How do you protect privacy / ownership? (Brief Q4)

*Owner isolation — enforced in model, not just UI:*
- Every `notes`, `actions`, `chats`, `audit_logs` doc has `owner_id = user_id`
- Every query filters `{"owner_id": str(owner_id)}` — see `search_notes()`, `get_actions()`, `get_chats()`
- RAG search: `search_notes(owner_id, query)` — User B can never retrieve User A’s notes, even if they ask the same question
- Toggle / delete check `owner_id` in query: `find_one({"_id": ..., "owner_id": ...})`
- Auth: bcrypt `hash_password` / `check_password`, session token, logout clears token

*Audit privacy:*
- Never log passwords, tokens, secrets, full emails
- `log_login_failed` logs domain only (`...@gmail.com` → `gmail.com`)
- `_safe_str` truncates to 200 chars, redacts `gsk_` / `sk-`
- Audit is append-only: no `update_one`, no `delete_one`, no `find()` without `owner_id`
- Audit never crashes app: try/except → `print()` → continue

*Chat privacy:*
- Chat history persisted in `chats` collection, owner-filtered
- No Clear Chat button — append-only by design, so you can prove what AI said

---

## 5. How does voice work? (Brief Q5)

*Primary: Groq Whisper `whisper-large-v3`*
- One key for LLM + voice, free tier, good on SA accents, fast (10-20s for 2 min)
- `utils/transcribe.py`: checks 25MB Groq limit → calls `client.audio.transcriptions.create()` → returns text
- Formats: `.mp3`, `.wav`, `.m4a`, `.ogg`, `.mp4`, max 25MB

*Fallback (app never crashes):*
- No key → “No GROQ_API_KEY — paste transcript manually”
- Too large → “Audio too large — max 25MB”
- Groq down → same paste fallback

*Human-in-the-loop:*
- Transcript shown in UI as editable text before AI processes it
- Whisper gets names wrong (“Dumisani” → “Doo-man-ee-sani”) — user corrects, then AI extracts. This is intentional: AI errors are visible, not hidden.

*Not used:* `faster-whisper` on Streamlit Cloud — too heavy, timeouts / OOM on free tier. Listed as future improvement only.

---

## 6. How does Ask My Notes (RAG) work? (Brief Q6)

1. *Retrieve:* MongoDB `$text` search on `notes` where `owner_id == user_id`, limit 3, fallback regex if index missing
2. *Generate:* Groq `temp 0.0`, prompt: “Answer ONLY from notes below. If not in notes, say exactly: ‘I don't have that in your notes.’ Cite [Note 1], [Note 2].”
3. *Cite:* UI shows source titles + summaries under answer
4. *Persist:* Every Q&A saved to `chats`, audit `chat.ask` / `chat.no_result`

*Hallucination test:*
Q: "What is the capital of France?"
A: "I don't have that in your notes."  ← Correct, NOT "Paris"
---

## 7. How does Plan My Day work? (Brief Q7)

Sort open actions by:
1. *Overdue first* (`due_date < today`)
2. *Priority:* High → Medium → Low
3. *Earliest due date* (`None` → `9999-12-31`, last)

Top 3 shown. This is not just “sort by date” — overdue beats High priority.

Filters: All / Open / Done / Overdue / No Date. `No Date` exists because AI returns `due_date = None` — manual To-Do never had this case.

---

## 8. Setup
pip install -r requirements.txt
streamlit run app.py
*Secrets — `.streamlit/secrets.toml` (NEVER commit):*
GROQ_API_KEY = "gsk_..."
MONGO_URI = "mongodb+srv://..."
*Deploy — Streamlit Cloud:*
1. Push to GitHub
2. New app → `app.py`
3. Settings → Secrets → paste above
4. `packages.txt` must contain `tesseract-ocr` for OCR on Cloud

---

## 9. Tests
python -m pytest tests/ -v
# 21 tests: safellm (5) + audit (3) + rag (5) + extractor (8)
Test file	What it proves
`test_safellm.py`	Injection blocked, PII masked, no invented date/owner
`test_audit.py`	No secrets in logs, metadata scrubbed, truncation
`test_rag.py`	Answers from notes, no-result says so, no cross-user leak
`test_extractor.py`	txt/docx/pdf/image/audio all handled, too-large blocked, no-key fallback, never crashes
---

## 10. Demo Script (3 min — use samples/)

1. *Login:* New user sees 0 notes. Login as demo → notes return (owner isolation)
2. *Add:* Paste `samples/01_meeting_notes.txt` → Process → 4 actions, Thabo = No date
3. *Safety:* Paste `samples/04_injection_test.txt` → Blocked, 0 saved, audit `note.blocked`
4. *Actions:* Tab 2 → Plan My Day overdue first, tick one, Clear Completed
5. *RAG:* Tab 3 → “What is Dumisani doing?” → cites Note 1. “Capital of France?” → “Not in your notes.”
6. *Ending:* “Private. Saved. Simple. Your notes, only yours, on any device.”

*Samples:*
- `samples/01_meeting_notes.txt` — normal meeting
- `samples/02_voice_transcript.txt` — Whisper transcript fallback
- `samples/03_study_notes.txt` — study notes
- `samples/04_injection_test.txt` — injection attack

---

## 11. Limitations & Future Improvements

- RAG uses keyword `$text` search, not embeddings — “overdue” won’t match notes that don’t contain the word. Actions board answers status questions instead.
- Whisper has no speaker labels — AssemblyAI would add Speaker 1/2 for meetings.
- No team sharing yet — `team_id` placeholder in audit for Pace Hub v9.
- No faster-whisper offline mode on Cloud (memory limit).

---

## Team 

- *Dumisani Mantjane* — https://silentd.github.io/SilentD/
— AI Organiser 

