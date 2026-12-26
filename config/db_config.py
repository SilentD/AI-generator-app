# Clear errors, no traceback for judges, lazy DB creation
# RULE: Only file that touches MongoClient. No other file imports pymongo.

import streamlit as st
from pymongo import MongoClient
from pymongo.errors import (
    OperationFailure,
    ServerSelectionTimeoutError,
    ConfigurationError,
    ConnectionFailure,
)
import certifi

# --- DB Name: Use ONE name everywhere ---
# MongoDB will CREATE this automatically on first insert_one.
# You do NOT need to create it in Atlas UI. If you do, it will vanish until first insert.
DB_NAME = str(st.secrets.get("DB_NAME"))

_client = None

def _get_mongo_uri() -> str | None:
    """Get URI from Secrets. Returns None + shows error if missing."""
    try:
        uri = st.secrets["MONGO_URI"]
        if not uri or not str(uri).strip():
            st.error("⚠️ **Config Error:** `MONGO_URI` is empty in Secrets.")
            st.info("Fix: Streamlit Cloud → App → Settings → Secrets → Add:\n\n`MONGO_URI = \"mongodb+srv://...\"`")
            st.info("Local: Create `.streamlit/secrets.toml` with same line. Never commit that file.")
            return None
        return str(uri).strip()
    except KeyError:
        st.error("⚠️ **Config Error:** `MONGO_URI` not found in Secrets.")
        st.info("Fix: Streamlit Cloud → App → Settings → Secrets → Add `MONGO_URI`")
        st.info("Local: Create `.streamlit/secrets.toml` with `MONGO_URI = \"mongodb+srv://...\"`")
        return None
    except Exception as e:
        st.error(f"⚠️ **Config Error:** Could not read Secrets: {e}")
        return None

def _show_connection_error(error: Exception):
    """Translate scary Mongo errors into human fix steps."""
    msg = str(error)

    # --- Error 8000 / Bad Auth ---
    if "8000" in msg or "bad auth" in msg.lower() or "authentication failed" in msg.lower():
        st.error("❌ **MongoDB Error 8000: Authentication Failed**")
        st.markdown("""
        **Fix in order:**
        1. **Atlas → Database Access** → Check user exists, password correct, role = `Read and write to any database`
        2. **Password has `@ # / ? % :` ?** → Change password to letters + numbers only, e.g. `Test1234`, update URI
        3. **Copy URI fresh:** Atlas → Database → Connect → Drivers → Copy URI, don't type it
        4. Update `MONGO_URI` in **both** `.streamlit/secrets.toml` (local) AND Streamlit Cloud → Secrets
        """)
        return

    # --- IP Whitelist / Timeout ---
    if isinstance(error, ServerSelectionTimeoutError) or "timed out" in msg.lower() or "server selection" in msg.lower():
        st.error("❌ **MongoDB Connection Timed Out - IP Blocked**")
        st.markdown("""
        **Fix:**
        1. Atlas → **Network Access** → **Add IP Address** → `0.0.0.0/0` (Allow access from anywhere)
        2. Wait 1 minute, then Streamlit Cloud → **Reboot App**
        3. For Streamlit Cloud you MUST use `0.0.0.0/0` - Cloud IPs change every deploy
        """)
        return

    # --- Bad URI / DNS ---
    if isinstance(error, ConfigurationError) or "invalid" in msg.lower() or "dns" in msg.lower():
        st.error("❌ **MongoDB URI is Invalid**")
        st.markdown("""
        **Fix:**
        1. URI must start with `mongodb+srv://`
        2. Must contain `@cluster...mongodb.net/`
        3. No spaces, no missing quotes in `secrets.toml`: `MONGO_URI = \"mongodb+srv://...\"`
        """)
        return

    # --- Generic ---
    st.error("❌ **Could not connect to MongoDB**")
    st.code(msg[:500])
    st.info("Check: Atlas Cluster is running (not paused), Network Access = 0.0.0.0/0, User + Password correct.")

@st.cache_resource
def get_client():
    """Single shared client. Cached so we don't reconnect on every rerun."""
    global _client
    if _client is not None:
        return _client

    uri = _get_mongo_uri()
    if not uri:
        return None

    try:
        client = MongoClient(
            uri,
            tlsCAFile=certifi.where(),
            serverSelectionTimeoutMS=8000,  # Fail fast, don't hang UI for 30s
            retryWrites=True,
        )
        # Force real connection NOW, so error shows here, not later in random controller
        client.admin.command("ping")
        _client = client
        return client
    except Exception as e:
        _show_connection_error(e)
        return None

def get_db():
    global _client
    if _client is None:
        _client = MongoClient(_get_mongo_uri(), tlsCAFile=certifi.where())
    return _client[DB_NAME]  

def ensure_indexes():
    db = get_db()
    db.user.create_index("email", unique=True)
    db.note.create_index([("raw_text", "text"), ("summary", "text"), ("title", "text")])
    db.action.create_index([("text", "text")])
    db.action.create_index([("owner_id", 1), ("status", 1), ("due_date", 1)])
    db.session.create_index("expires_at", expireAfterSeconds=0)
    db.audit_log.create_index([("user_id", 1), ("created_at", -1)])
    db.chat.create_index([("owner_id", 1), ("created_at", -1)])
    return True

def get_collections():
    """Return dict of collections. If DB is None, return None so caller can show error."""
    db = get_db()
    if db is None:
        return None
    return {
        "user": db["user"],
        "session": db["session"],
        "note": db["notes"],
        "action": db["action"],
        "audit_log": db["audit_log"],
        "chat": db["chat"]
    }

def is_db_connected() -> bool:
    """Quick health check for app.py / dashboard footer. Never crashes."""
    try:
        client = get_client()
        if client is None:
            return False
        client.admin.command("ping")
        return True
    except Exception:
        return False

