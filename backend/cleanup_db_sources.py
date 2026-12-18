"""One-time cleanup: remove Deutsche Bank disclosure regulations (and everything
derived from them) from Firestore after they were dropped from data/sources.json.

Matches a regulation as a "Deutsche Bank source" when its url points at db.com or
its issuing_body / source / title mentions Deutsche Bank. For every match it also
deletes the associated sections, impact_edges and action_items, plus any
ingested_refs dedupe entries for db.com so the pages are not re-ingested.

Usage:
    python cleanup_db_sources.py            # show what would be deleted (dry run)
    python cleanup_db_sources.py --apply    # actually delete

Requires ADC (`gcloud auth application-default login`) or the mounted WIF config.
"""
import argparse
import logging

from google.cloud import firestore

import config
from services.firestore_store import get_db

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger("cleanup")

_MATCH_TERMS = ("db.com", "deutsche bank")


def _is_db_source(reg: dict) -> bool:
    haystack = " ".join(
        str(reg.get(field, "")) for field in ("url", "issuing_body", "source", "title")
    ).lower()
    return any(term in haystack for term in _MATCH_TERMS)


def _delete_by_regulation(collection: str, reg_id: str, apply: bool) -> int:
    q = get_db().collection(collection).where(
        filter=firestore.FieldFilter("regulation_id", "==", reg_id))
    docs = list(q.stream())
    if apply:
        for d in docs:
            d.reference.delete()
    return len(docs)


def cleanup(apply: bool) -> None:
    db = get_db()
    regs = [d.to_dict() for d in db.collection(config.COL_REGULATIONS).stream()]
    matches = [r for r in regs if _is_db_source(r)]

    logger.info("Scanned %d regulations; %d match Deutsche Bank sources.",
                len(regs), len(matches))

    totals = {"regulations": 0, "sections": 0, "edges": 0, "actions": 0}
    for reg in matches:
        reg_id = reg.get("id")
        if not reg_id:
            continue
        logger.info("%s regulation %s | %s | %s",
                    "Deleting" if apply else "[dry-run] would delete",
                    reg_id, reg.get("title", "")[:70], reg.get("url", ""))
        totals["sections"] += _delete_by_regulation(config.COL_SECTIONS, reg_id, apply)
        totals["edges"] += _delete_by_regulation(config.COL_EDGES, reg_id, apply)
        totals["actions"] += _delete_by_regulation(config.COL_ACTIONS, reg_id, apply)
        if apply:
            db.collection(config.COL_REGULATIONS).document(reg_id).delete()
        totals["regulations"] += 1

    # Remove dedupe refs so the db.com pages are not treated as "already seen".
    refs = list(db.collection(config.COL_SOURCES_SEEN).stream())
    ref_deleted = 0
    for ref in refs:
        data = ref.to_dict() or {}
        if any(term in str(data.get("url", "")).lower() for term in _MATCH_TERMS):
            if apply:
                ref.reference.delete()
            ref_deleted += 1

    logger.info(
        "%s: regulations=%d sections=%d edges=%d actions=%d ingested_refs=%d",
        "Deleted" if apply else "Would delete",
        totals["regulations"], totals["sections"], totals["edges"],
        totals["actions"], ref_deleted,
    )
    if not apply:
        logger.info("Dry run only. Re-run with --apply to perform the deletion.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Remove Deutsche Bank sources from Firestore.")
    parser.add_argument("--apply", action="store_true",
                        help="Actually delete (default is a dry run).")
    args = parser.parse_args()
    cleanup(apply=args.apply)
