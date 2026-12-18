"""Thin wrapper around Vertex AI (Gemini + embeddings) via the google-genai SDK.

Authentication uses Application Default Credentials, which resolve to:
  * `gcloud auth login --update-adc` when running locally, and
  * the mounted Workload Identity Federation config on OpenShift
    (GOOGLE_APPLICATION_CREDENTIALS=/var/run/secrets/gcp/config.json),
matching the pattern proven in openshift-api/app.py.
"""
import json
import logging
import random
import re
import time
from typing import Any, Callable, TypeVar

from google import genai
from google.genai import types
from google.genai import errors as genai_errors

import config

logger = logging.getLogger(__name__)

_client: genai.Client | None = None

_T = TypeVar("_T")

# Retry tuning for transient Vertex AI throttling (HTTP 429 / 503).
_RETRY_STATUSES = {429, 503}
_MAX_RETRIES = 6
_BASE_DELAY = 4.0  # seconds; grows exponentially with jitter.


def _with_retry(func: Callable[[], _T], what: str) -> _T:
    """Call ``func`` retrying on transient 429/503 errors with backoff."""
    for attempt in range(_MAX_RETRIES):
        try:
            return func()
        except genai_errors.APIError as exc:
            code = getattr(exc, "code", None)
            if code not in _RETRY_STATUSES or attempt == _MAX_RETRIES - 1:
                raise
            delay = _BASE_DELAY * (2 ** attempt) + random.uniform(0, 1.5)
            logger.warning(
                "%s hit %s; retrying in %.1fs (attempt %d/%d)",
                what, code, delay, attempt + 1, _MAX_RETRIES,
            )
            time.sleep(delay)
    raise RuntimeError("unreachable")  # pragma: no cover


def get_client() -> genai.Client:
    """Lazily create a Vertex-backed genai client (ADC / WIF credentials)."""
    global _client
    if _client is None:
        logger.info(
            "Initializing Vertex AI genai client (project=%s, location=%s)",
            config.PROJECT_ID,
            config.LOCATION,
        )
        _client = genai.Client(
            vertexai=True,
            project=config.PROJECT_ID,
            location=config.LOCATION,
        )
    return _client


def generate_text(prompt: str, system_instruction: str | None = None,
                  temperature: float = 0.2) -> str:
    """Return plain-text output from Gemini."""
    client = get_client()
    resp = _with_retry(
        lambda: client.models.generate_content(
            model=config.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=temperature,
                system_instruction=system_instruction,
            ),
        ),
        "generate_text",
    )
    return (resp.text or "").strip()


def generate_json(prompt: str, system_instruction: str | None = None,
                  temperature: float = 0.1) -> Any:
    """Return parsed JSON output from Gemini.

    Requests JSON mime type and defensively extracts the first JSON object /
    array if the model wraps the payload in prose or code fences.
    """
    client = get_client()
    resp = _with_retry(
        lambda: client.models.generate_content(
            model=config.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=temperature,
                system_instruction=system_instruction,
                response_mime_type="application/json",
            ),
        ),
        "generate_json",
    )
    text = (resp.text or "").strip()
    return _parse_json(text)


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed a batch of texts, returning one vector per input."""
    if not texts:
        return []
    client = get_client()
    resp = _with_retry(
        lambda: client.models.embed_content(
            model=config.EMBED_MODEL,
            contents=texts,
            config=types.EmbedContentConfig(
                output_dimensionality=config.EMBED_DIMENSIONS,
            ),
        ),
        "embed_texts",
    )
    return [list(e.values) for e in resp.embeddings]


def embed_text(text: str) -> list[float]:
    """Embed a single text and return its vector."""
    vectors = embed_texts([text])
    return vectors[0] if vectors else []


def _parse_json(text: str) -> Any:
    """Best-effort JSON parsing that tolerates code fences / surrounding prose."""
    if not text:
        raise ValueError("Empty response from model")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Strip ```json ... ``` fences if present.
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    if fenced:
        try:
            return json.loads(fenced.group(1).strip())
        except json.JSONDecodeError:
            pass

    # Fall back to the first balanced { } or [ ] block.
    for open_ch, close_ch in (("{", "}"), ("[", "]")):
        start = text.find(open_ch)
        end = text.rfind(close_ch)
        if start != -1 and end != -1 and end > start:
            try:
                return json.loads(text[start:end + 1])
            except json.JSONDecodeError:
                continue
    raise ValueError(f"Could not parse JSON from model response: {text[:200]}")
