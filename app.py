# app.py
import streamlit as st
from config.db_config import get_db, ensure_indexes
from controllers.auth_controller import signup, login, logout, get_current_user
from utils.extractor import extract_text

st.set_page_config(page_title="SafeNotes AI Organiser", layout="wide")
ensure_indexes()

# ---------- AUTH GATE ----------
user = get_current_user()
if not get_db:
    st.warning("Database connection error")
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

    if st.button("Save note (Sprint 2: + AI extract)", use_container_width=True):
        st.warning("Sprint 2 will wire this to SafeLLM + Groq + MongoDB. For now, extraction above is the test.")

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