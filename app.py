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
    st.info("Sprint 1: Upload works. AI extraction lands in Sprint 2.")

    col1, col2 = st.columns(2)
    with col1:
        pasted = st.text_area("Paste notes", height=180, placeholder="Meeting notes, voice transcript, messy text...")
    with col2:
        uploaded = st.file_uploader(
            "Or upload a file",
            type=["txt", "pdf", "docx", "png", "jpg", "jpeg", "mp3", "wav", "m4a", "ogg", "mp4"]
        )
        if uploaded:
            text, source, err = extract_text(uploaded)
            if err:
                st.error(err)
            else:
                st.success(f"Extracted {len(text)} chars from {source} file.")
                st.text_area("Extracted text (edit before saving)", value=text, height=180, key="extracted_preview")

        # Keep extracted / pasted text in session so it survives rerun
    if uploaded and 'extracted_preview' in st.session_state:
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
                st.error(err)
            else:
                for w in warnings:
                    st.warning(w)
                st.success(f"Saved! Summary: {note['summary']} | {len(actions)} action(s) extracted.")
                for a in actions:
                    due = a["due_date"] or "No date"
                    st.write(f"- {a['text']} | Owner: {a['owner']} | Due: {due} | {a['priority']}")
                st.rerun()
with tab2:
    st.subheader("Your actions")
    st.info("Sprint 3: Actions board - All / Open / Done / Overdue + Plan My Day")
    st.write("No actions yet. Add a note in Tab 1 first.")

with tab3:
    st.subheader("Ask My Notes")
    st.info("Sprint 4: RAG - search only your notes, answer with citations")
    q = st.text_input("Ask anything about your notes...", placeholder="What did Dumisani ask me to do?")
    if q:
        st.write("Sprint 4 will answer this from your notes only.")