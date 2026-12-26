# utils/extractor.py
import io
from utils.transcribe import transcribe_audio

def extract_text(uploaded_file):
    """
    uploaded_file: Streamlit UploadedFile
    Returns: (text, source_type, error_or_None)
    source_type: text|pdf|docx|image|audio
    """
    filename = uploaded_file.name.lower()
    data = uploaded_file.read()

    if filename.endswith(".txt"):
        try:
            return data.decode("utf-8", errors="ignore"), "text", None
        except Exception as e:
            return "", "text", f"Could not read .txt: {e}"

    if filename.endswith(".pdf"):
        try:
            from pypdf import PdfReader
            reader = PdfReader(io.BytesIO(data))
            pages = reader.pages[:20]  # MAX_PDF_PAGES
            text = "\n".join([(p.extract_text() or "") for p in pages])
            if not text.strip():
                return "", "pdf", "PDF has no readable text (scanned image?). Try screenshot + OCR."
            return text, "pdf", None
        except Exception as e:
            return "", "pdf", f"Could not read PDF: {e}"

    if filename.endswith(".docx"):
        try:
            from docx import Document
            doc = Document(io.BytesIO(data))
            parts = [p.text for p in doc.paragraphs]
            for table in doc.tables:
                for row in table.rows:
                    for cell in row.cells:
                        parts.append(cell.text)
            text = "\n".join(parts)
            return text, "docx", None
        except Exception as e:
            return "", "docx", f"Could not read .docx: {e}"

    if filename.endswith((".png", ".jpg", ".jpeg")):
        try:
            from PIL import Image
            import pytesseract
            img = Image.open(io.BytesIO(data))
            text = pytesseract.image_to_string(img).strip()
            if not text:
                return "", "image", "OCR found no text in image. Try a clearer screenshot."
            return text, "image", None
        except Exception as e:
            return "", "image", f"OCR not available: {e}. Paste text instead."

    if filename.endswith((".mp3", ".wav", ".m4a", ".ogg", ".mp4")):
        text, err = transcribe_audio(data, uploaded_file.name)
        return text, "audio", err

    return "", "unknown", f"Unsupported file type: {filename}"