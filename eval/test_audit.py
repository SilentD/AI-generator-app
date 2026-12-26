from utils.audit import _safe_str, _safe_metadata

def test_no_secret_logged():
    assert _safe_str("gsk_abc123456789") == "[REDACTED_SECRET]"
    assert _safe_str("sk-abc123") == "[REDACTED_SECRET]"

def test_metadata_scrubs_password():
    out = _safe_metadata({"password": "123", "source_type": "text", "email": "a@b.com"})
    assert "password" not in out and "email" not in out
    assert out["source_type"] == "text"

def test_truncate():
    assert "...[truncated]" in _safe_str("x" * 500)