# app.py
from pandas.core.apply import ResType
import streamlit as st
from config.db_config import get_db, ensure_indexes
from controllers import auth_controller
from controllers.auth_controller import signup, login, logout, get_current_user
from utils.extractor import extract_text


st.set_page_config(page_title="SafeNotes AI Organiser", layout="wide")
ensure_indexes()

def _restore_session() -> dict | None:
    """
    Called on EVERY rerun, before routing.
    1. If user already in session_state -> return it (fast path, no DB hit)
    2. Else if token in session_state -> validate it
    3. Else if token in URL (?session=) -> validate it, restore session_state
    4. Else -> None (show login)
    """
    user = st.session_state.get("user")
    if user:
        normalised = _normalise_user(user)
        st.session_state["user"] = normalised
        return normalised

    token = st.session_state.get("session_token")
    from_query = False

    if not token:
        query_token = st.query_params.get("session")
        if isinstance(query_token, list):
            query_token = query_token[0] if query_token else None
        if query_token:
            token = str(query_token)
            from_query = True

    if not token:
        return None

    if auth_controller is None:
        return None

    restored_user = auth_controller.validate_session(str(token))
    if not restored_user:
        st.session_state["session_token"] = None
        st.session_state["user"] = None
        if "session" in st.query_params:
            del st.query_params["session"]
        return None

    normalised_user = _normalise_user(restored_user)
    st.session_state["session_token"] = str(token)
    st.session_state["user"] = normalised_user
    if from_query:
        st.query_params["session"] = str(token)

    return normalised_user

def _normalise_user(user: dict) -> dict:
    """Ensure user has string _id, name, email - views/controllers expect strings."""
    if not isinstance(user, dict):
        return user
    out = dict(user)
    if "_id" in out:
        out["_id"] = str(out["_id"])
    # Don't leak password_hash to views
    out.pop("password_hash", None)
    out.pop("password", None)
    return out

# ---------- AUTH GATE ----------
user = _restore_session()
if not user:
    st.title("SafeNotes AI Organiser")
    st.caption("Paste or upload messy notes. SafeLLM turns them into actions. Ask your notes anything.")
    tab_login, tab_signup = st.tabs(["Login", "Sign Up"])

    with tab_login:
        email = st.text_input("Email", key="login_email")
        password = st.text_input("Password", type="password", key="login_pw")
        if st.button("Login", use_container_width=True):
            ok, msg = login(email, password)
            if ok:
                st.rerun()
            else:
                st.error(msg)

    with tab_signup:
        name = st.text_input("Name", key="su_name")
        email2 = st.text_input("Email", key="su_email")
        pw2 = st.text_input("Password", type="password", key="su_pw")
        if st.button("Create account", use_container_width=True):
            ok, msg = signup(str(name), str(email2), pw2)
            if ok:
                st.success("Account created. Please login.")
            else:
                st.error(msg)
        st.rerun()
    st.stop()

# ---------- LOGGED IN ----------
st.sidebar.title(f"Hi, {user.get('name', user.get('email'))}")
st.sidebar.caption(user.get("email"))
if st.sidebar.button("Logout"):
    logout()
    st.rerun()

st.title("SafeNotes AI Organiser")

tab1, tab2, tab3 = st.tabs(["➕ Add Notes", "✅ Actions", "💬 Ask My Notes"])

with tab1:
    st.subheader("Add a note")
    
    col1, col2 = st.columns(2)
    with col1:
        pasted = st.text_area(
            "Paste notes",
            height=180,
            placeholder="Meeting notes, voice transcript, messy text...",
        )
    with col2:
        uploaded = st.file_uploader(
            "Or upload a file",
            type=["txt", "pdf", "docx", "png", "jpg", "jpeg", "mp3", "wav", "m4a", "ogg", "mp4"],
        )
        if uploaded:
            text, source, err = extract_text(uploaded)
            if err:
                st.error(err)
            else:
                st.success(f"Extracted {len(text)} chars from {source} file.")
                st.text_area(
                    "Extracted text (edit before saving)",
                    value=text,
                    height=180,
                    key="extracted_preview",
                )

    if uploaded and "extracted_preview" in st.session_state:
        final_text = st.session_state["extracted_preview"]
    else:
        final_text = pasted

    title = st.text_input("Note title", value="Untitled note", key="note_title")

    if st.button("✨ Process with AI", use_container_width=True):
        if not final_text or not final_text.strip():
            st.error("Paste notes or upload a file first.")
        else:
            with st.spinner("SafeLLM checking + Groq extracting..."):
                from controllers.notes_controller import process_note

                source = "upload" if uploaded else "text"
                note, actions, warnings, err = process_note(
                    owner_id=user.get("_id") or user.get("id") or user.get("email"),
                    raw_text=final_text,
                    source_type=source,
                    title=title,
                )
            if err:
                st.session_state.pop("last_processed", None)
                st.error(err)
            else:
                st.session_state["last_processed"] = {
                    "note": note,
                    "actions": actions,
                    "warnings": warnings,
                }

    result = st.session_state.get("last_processed")
    if result:
        for w in result["warnings"]:
            st.warning(w)
        note = result["note"]
        actions = result["actions"]
        st.success(
            f"Saved! Summary: {note['summary']} | {len(actions)} action(s) extracted."
        )
        for a in actions:
            due = a["due_date"] or "No date"
            st.write(
                f"- {a['text']} | Owner: {a['owner']} | Due: {due} | {a['priority']}"
            )
       
                
with tab2:
    st.subheader("Your actions")
    owner_id = user.get("_id") or user.get("id") or user.get("email")

    from controllers.action_controller import get_filtered_actions, plan_my_day, counts
    from models.action_model import toggle_action, delete_action, clear_completed
    from datetime import date as _date

    open_n, done_n, total_n, overdue_n = counts(owner_id)
    st.caption(f"{open_n} open • {done_n} done • {total_n} total • 🔴 {overdue_n} overdue")

    # --- Plan My Day ---
    with st.expander("☀️ Plan My Day - Top 3", expanded=True):
        top3 = plan_my_day(owner_id)
        if not top3:
            st.write("Nothing open. Add a note in Tab 1.")
        else:
            for i, a in enumerate(top3, 1):
                due = a.get("due_date") or "No date"
                overdue = " 🔴 OVERDUE" if (a.get("due_date") and a["due_date"] < _date.today().isoformat()) else ""
                st.write(f"**{i}.** {a['text']} | {a['owner']} | {due}{overdue} | {a['priority']}")

    # --- Filter ---
    filt = st.segmented_control(
        "Filter", ["All", "Open", "Done", "Overdue", "No Date"],
        default="All", key="action_filter"
    )
    actions = get_filtered_actions(owner_id, filt)

    if not actions:
        st.info(f"No actions in '{filt}'. Add a note in Tab 1.")
    else:
        for a in actions:
            aid = str(a["_id"])
            is_done = a["status"] == "done"
            due = a.get("due_date") or "No date"
            is_overdue = (not is_done and a.get("due_date") and a["due_date"] < _date.today().isoformat())
            overdue_label = " 🔴 Overdue" if is_overdue else ""
            title = f"~~{a['text']}~~" if is_done else a['text']

            col1, col2, col3 = st.columns([0.08, 0.78, 0.14])
            with col1:
                if st.checkbox("Task Completed", value=is_done, key=f"chk_{aid}", label_visibility="collapsed"):
                    if not is_done:
                        toggle_action(owner_id, aid)
                        st.rerun()
                else:
                    if is_done:
                        toggle_action(owner_id, aid)
                        st.rerun()
            with col2:
                st.write(f"{title}  •  {a['owner']}  •  📅 {due}{overdue_label}  •  {a['priority']}")
            with col3:
                if st.button("🗑️", key=f"del_{aid}"):
                    delete_action(owner_id, aid)
                    st.rerun()

    # --- Clear Completed ---
    if done_n > 0:
        if st.button(f"🧹 Clear Completed ({done_n})", use_container_width=True):
            clear_completed(owner_id)
            st.rerun()
with tab3:
    st.subheader("Ask My Notes")
    st.caption("Answers only from YOUR notes. History is saved - it survives logout.")
    owner_id = user.get("_id") or user.get("id") or user.get("email")

    from models.chat_model import get_chats

    # --- History (persisted) ---
    history = get_chats(owner_id, limit=20)
    if not history:
        st.info("No conversation yet. Ask your first question below.")
    else:
        for turn in history:
            with st.chat_message("user"):
                st.write(turn["question"])
            with st.chat_message("assistant"):
                st.write(turn["answer"])
                if turn.get("sources"):
                    st.caption("Sources: " + ", ".join(turn["sources"]))

    # --- New question ---
    q = st.chat_input("Ask anything about your notes...")
    if q:
        with st.spinner("Searching your notes only..."):
            from controllers.chat_controller import ask_my_notes
            answer, sources, err = ask_my_notes(owner_id, q)
        if err:
            st.error(err)
        else:
            with st.chat_message("user"):
                st.write(q)
            with st.chat_message("assistant"):
                st.write(answer)
                if sources:
                    st.caption("Sources: " + ", ".join([s["title"] for s in sources]))







  