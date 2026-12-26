# tests/test_extractor.py
import io
from unittest.mock import patch, MagicMock
from utils.extractor import extract_text

class FakeUpload:
    def __init__(self, name, data: bytes):
        self.name = name
        self._data = data
    def read(self):
        return self._data

def test_txt_extract():
    f = FakeUpload("notes.txt", b"Hello Dumisani, send report")
    text, source, err = extract_text(f)
    assert err is None
    assert source == "text"
    assert "Dumisani" in text

def test_unsupported_type():
    f = FakeUpload("file.exe", b"xxx")
    _, _, err = extract_text(f)
    assert "Unsupported" in err

def test_pdf_empty_returns_clean_error():
    # Real pypdf on empty bytes should not crash, must return error string
    f = FakeUpload("empty.pdf", b"not a pdf")
    _, _, err = extract_text(f)
    assert err is not None
    assert "Could not read PDF" in err

def test_audio_too_large_blocked():
    # 26MB fake audio - transcribe.py must block before calling Groq
    big = b"x" * (26 * 1024 * 1024)
    f = FakeUpload("voice.mp3", big)
    text, source, err = extract_text(f)
    assert source == "audio"
    assert text == ""
    assert "too large" in err.lower()

def test_audio_no_key_fallback():
    with patch("utils.transcribe.get_groq_key", return_value=""):
        f = FakeUpload("voice.mp3", b"fake audio")
        text, source, err = extract_text(f)
        assert source == "audio"
        assert "No GROQ_API_KEY" in err or "Paste" in err
        assert text == ""

def test_audio_success_mocked():
    with patch("utils.transcribe.get_groq_key", return_value="gsk_fake"):
        with patch("utils.transcribe.Groq") if False else patch("groq.Groq") as MockGroq:
            mock_client = MagicMock()
            mock_client.audio.transcriptions.create.return_value = "Dumisani send report"
            MockGroq.return_value = mock_client
            f = FakeUpload("voice.mp3", b"fake audio bytes")
            text, source, err = extract_text(f)
            assert err is None
            assert "Dumisani" in text

def test_docx_extract():
    # Build a real .docx in memory
    from docx import Document
    buf = io.BytesIO()
    doc = Document()
    doc.add_paragraph("Thabo, book venue")
    doc.save(buf)
    f = FakeUpload("notes.docx", buf.getvalue())
    text, source, err = extract_text(f)
    assert err is None
    assert source == "docx"
    assert "Thabo" in text

def test_image_ocr_no_text():
    # Blank white image - OCR should return clean error, not crash
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (100, 100), "white").save(buf, format="PNG")
    f = FakeUpload("shot.png", buf.getvalue())
    text, source, err = extract_text(f)
    assert source == "image"
    # Either empty with error, or empty text - both OK, must not raise
    assert isinstance(text, str)