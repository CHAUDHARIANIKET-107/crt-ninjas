"""Extract plain text from uploaded regulatory documents (PDF / HTML / text)."""
import io
import logging
import re

logger = logging.getLogger(__name__)


def extract_text(data: bytes, filename: str = "", content_type: str = "") -> str:
    """Extract plain text from raw bytes based on file type."""
    name = (filename or "").lower()
    ctype = (content_type or "").lower()

    if name.endswith(".pdf") or "pdf" in ctype:
        return _from_pdf(data)
    if name.endswith((".html", ".htm")) or "html" in ctype:
        return html_to_text(data.decode("utf-8", errors="ignore"))
    # Default: treat as UTF-8 text.
    return data.decode("utf-8", errors="ignore").strip()


def _from_pdf(data: bytes) -> str:
    try:
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        pages = [page.extract_text() or "" for page in reader.pages]
        return _normalize("\n\n".join(pages))
    except Exception as exc:  # noqa: BLE001 - surface a readable error to the API layer
        logger.error("Failed to parse PDF: %s", exc)
        raise ValueError(f"Could not extract text from PDF: {exc}") from exc


def html_to_text(html: str) -> str:
    """Convert an HTML document to readable plain text."""
    try:
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(html, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()
        return _normalize(soup.get_text(separator="\n"))
    except Exception:  # noqa: BLE001 - fall back to a naive tag strip
        return _normalize(re.sub(r"<[^>]+>", " ", html))


def _normalize(text: str) -> str:
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
