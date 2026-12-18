"""Ingestion: manual upload of documents and scheduled pull from public
regulatory RSS/Atom feeds (EUR-Lex, FCA).
"""
import hashlib
import json
import logging
from typing import Any

import requests

import config
from services import firestore_store as store
from services import parsing, pipeline

logger = logging.getLogger(__name__)

_USER_AGENT = "crit-ninjas-regintel/1.0 (hackathon)"
_REQUEST_TIMEOUT = 20


def ingest_document(
    raw_text: str,
    title: str = "",
    source: str = "manual-upload",
    jurisdiction: str = "",
    issuing_body: str = "",
    url: str = "",
    analyze: bool = True,
) -> dict[str, Any]:
    """Store a regulation document and (optionally) run the analysis pipeline."""
    if not raw_text or not raw_text.strip():
        raise ValueError("Document text is empty")

    reg_id = store.create_regulation({
        "title": title,
        "source": source,
        "jurisdiction": jurisdiction,
        "issuing_body": issuing_body,
        "url": url,
        "raw_text": raw_text,
        "status": "ingested",
    })

    result: dict[str, Any] = {"regulation_id": reg_id, "status": "ingested"}
    if analyze:
        try:
            result.update(pipeline.analyze_regulation(reg_id))
            result["status"] = "analyzed"
        except Exception as exc:  # noqa: BLE001 - keep the ingested doc, report failure
            logger.error("Analysis failed for %s: %s", reg_id, exc, exc_info=True)
            store.update_regulation(reg_id, {"status": "analysis_failed",
                                             "error": str(exc)})
            result["status"] = "analysis_failed"
            result["error"] = str(exc)
    return result


def ingest_upload(data: bytes, filename: str, content_type: str = "",
                  **meta: Any) -> dict[str, Any]:
    """Extract text from an uploaded file and ingest it."""
    text = parsing.extract_text(data, filename=filename, content_type=content_type)
    meta.setdefault("title", filename)
    meta.setdefault("source", "manual-upload")
    return ingest_document(raw_text=text, **meta)


def _load_sources() -> tuple[list[dict], list[dict]]:
    try:
        with open(config.SOURCES_FILE, encoding="utf-8") as fh:
            data = json.load(fh)
            return data.get("feeds", []), data.get("html_sources", [])
    except FileNotFoundError:
        logger.warning("Sources file not found: %s", config.SOURCES_FILE)
        return [], []


def pull_sources(max_per_feed: int = 3) -> dict[str, Any]:
    """Poll configured regulatory feeds and HTML sources, ingest new items (deduplicated)."""
    import feedparser  # imported lazily to speed up cold start

    feeds, html_sources = _load_sources()
    ingested: list[dict[str, Any]] = []
    skipped = 0

    for feed in feeds:
        feed_url = feed.get("url")
        if not feed_url:
            continue
        logger.info("Pulling feed: %s", feed.get("name", feed_url))
        try:
            parsed = feedparser.parse(feed_url, request_headers={"User-Agent": _USER_AGENT})
        except Exception as exc:  # noqa: BLE001
            logger.error("Failed to parse feed %s: %s", feed_url, exc)
            continue

        for entry in parsed.entries[:max_per_feed]:
            link = entry.get("link", "")
            ref_key = hashlib.sha256((link or entry.get("id", "")).encode()).hexdigest()
            if store.is_ref_seen(ref_key):
                skipped += 1
                continue

            text = _fetch_entry_text(entry)
            if not text:
                store.mark_ref_seen(ref_key, {"url": link, "reason": "no-content"})
                continue

            try:
                res = ingest_document(
                    raw_text=text,
                    title=entry.get("title", "Untitled regulatory update"),
                    source=feed.get("name", "feed"),
                    jurisdiction=feed.get("jurisdiction", ""),
                    issuing_body=feed.get("issuing_body", ""),
                    url=link,
                )
                store.mark_ref_seen(ref_key, {"url": link,
                                              "regulation_id": res["regulation_id"]})
                ingested.append(res)
            except Exception as exc:  # noqa: BLE001
                logger.error("Failed to ingest feed entry %s: %s", link, exc)

    # Pull static HTML sources (e.g. bank disclosure pages).
    for source in html_sources:
        src_url = source.get("url")
        if not src_url:
            continue
        ref_key = hashlib.sha256(src_url.encode()).hexdigest()
        if store.is_ref_seen(ref_key):
            skipped += 1
            logger.info("Skipping already-seen HTML source: %s", source.get("name", src_url))
            continue

        logger.info("Pulling HTML source: %s", source.get("name", src_url))
        try:
            resp = requests.get(src_url, timeout=_REQUEST_TIMEOUT,
                                headers={"User-Agent": _USER_AGENT})
            resp.raise_for_status()
            text = parsing.html_to_text(resp.text)
            if len(text) < 200:
                logger.warning("HTML source too short, skipping: %s", src_url)
                continue
            res = ingest_document(
                raw_text=text,
                title=source.get("name", src_url),
                source="html-source",
                jurisdiction=source.get("jurisdiction", ""),
                issuing_body=source.get("issuing_body", ""),
                url=src_url,
            )
            store.mark_ref_seen(ref_key, {"url": src_url,
                                          "regulation_id": res["regulation_id"]})
            ingested.append(res)
        except Exception as exc:  # noqa: BLE001
            logger.error("Failed to ingest HTML source %s: %s", src_url, exc)

    return {"ingested": ingested, "ingested_count": len(ingested), "skipped": skipped}


def _fetch_entry_text(entry: Any) -> str:
    """Prefer full-content fetch of the linked page; fall back to feed summary."""
    link = entry.get("link", "")
    if link:
        try:
            resp = requests.get(link, timeout=_REQUEST_TIMEOUT,
                                headers={"User-Agent": _USER_AGENT})
            if resp.ok and resp.text:
                text = parsing.html_to_text(resp.text)
                if len(text) > 400:
                    return text
        except requests.RequestException as exc:
            logger.warning("Could not fetch %s: %s", link, exc)

    # Fall back to the feed-provided summary/content.
    if entry.get("summary"):
        return parsing.html_to_text(entry["summary"])
    content = entry.get("content")
    if content and isinstance(content, list) and content:
        return parsing.html_to_text(content[0].get("value", ""))
    return ""
