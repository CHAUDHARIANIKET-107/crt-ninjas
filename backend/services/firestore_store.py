"""Firestore-backed data access for regulations, the knowledge graph and the
compliance workflow.

The "knowledge graph" is modelled as document collections:
  * bank_entities  -> nodes (bank processes / systems / products)
  * regulations    -> ingested regulatory updates
  * sections       -> clauses extracted from a regulation
  * impact_edges   -> edges linking a section to an impacted bank entity
  * action_items   -> suggested compliance actions (workflow)
"""
import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from google.cloud import firestore

import config

logger = logging.getLogger(__name__)

_db: firestore.Client | None = None


def get_db() -> firestore.Client:
    global _db
    if _db is None:
        logger.info("Initializing Firestore client (project=%s, database=%s)",
                    config.PROJECT_ID, config.FIRESTORE_DATABASE)
        _db = firestore.Client(
            project=config.PROJECT_ID,
            database=config.FIRESTORE_DATABASE,
        )
    return _db


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_id() -> str:
    return uuid.uuid4().hex


# --- Bank entities (graph nodes) --------------------------------------------
def upsert_entity(entity: dict[str, Any]) -> str:
    entity_id = entity.get("id") or new_id()
    entity["id"] = entity_id
    entity.setdefault("updated_at", _now())
    get_db().collection(config.COL_ENTITIES).document(entity_id).set(entity)
    return entity_id


def list_entities() -> list[dict[str, Any]]:
    return [d.to_dict() for d in get_db().collection(config.COL_ENTITIES).stream()]


# --- Regulations -------------------------------------------------------------
def create_regulation(reg: dict[str, Any]) -> str:
    reg_id = reg.get("id") or new_id()
    reg["id"] = reg_id
    reg.setdefault("created_at", _now())
    reg.setdefault("status", "ingested")
    get_db().collection(config.COL_REGULATIONS).document(reg_id).set(reg)
    return reg_id


def update_regulation(reg_id: str, fields: dict[str, Any]) -> None:
    fields["updated_at"] = _now()
    get_db().collection(config.COL_REGULATIONS).document(reg_id).update(fields)


def get_regulation(reg_id: str) -> dict[str, Any] | None:
    doc = get_db().collection(config.COL_REGULATIONS).document(reg_id).get()
    return doc.to_dict() if doc.exists else None


def list_regulations() -> list[dict[str, Any]]:
    regs = [d.to_dict() for d in get_db().collection(config.COL_REGULATIONS).stream()]
    regs.sort(key=lambda r: r.get("created_at", ""), reverse=True)
    return regs


# --- Sections ----------------------------------------------------------------
def add_sections(reg_id: str, sections: list[dict[str, Any]]) -> None:
    batch = get_db().batch()
    col = get_db().collection(config.COL_SECTIONS)
    for section in sections:
        section_id = section.get("id") or new_id()
        section["id"] = section_id
        section["regulation_id"] = reg_id
        batch.set(col.document(section_id), section)
    batch.commit()


def list_sections(reg_id: str) -> list[dict[str, Any]]:
    q = get_db().collection(config.COL_SECTIONS).where(
        filter=firestore.FieldFilter("regulation_id", "==", reg_id))
    sections = [d.to_dict() for d in q.stream()]
    sections.sort(key=lambda s: s.get("order", 0))
    return sections


# --- Impact edges (graph edges) ---------------------------------------------
def add_edges(edges: list[dict[str, Any]]) -> None:
    if not edges:
        return
    batch = get_db().batch()
    col = get_db().collection(config.COL_EDGES)
    for edge in edges:
        edge_id = edge.get("id") or new_id()
        edge["id"] = edge_id
        edge.setdefault("created_at", _now())
        batch.set(col.document(edge_id), edge)
    batch.commit()


def list_edges(reg_id: str) -> list[dict[str, Any]]:
    q = get_db().collection(config.COL_EDGES).where(
        filter=firestore.FieldFilter("regulation_id", "==", reg_id))
    return [d.to_dict() for d in q.stream()]


# --- Action items (workflow) -------------------------------------------------
def add_actions(actions: list[dict[str, Any]]) -> None:
    if not actions:
        return
    batch = get_db().batch()
    col = get_db().collection(config.COL_ACTIONS)
    for action in actions:
        action_id = action.get("id") or new_id()
        action["id"] = action_id
        action.setdefault("status", "new")
        action.setdefault("created_at", _now())
        batch.set(col.document(action_id), action)
    batch.commit()


def list_actions(reg_id: str | None = None,
                 status: str | None = None) -> list[dict[str, Any]]:
    col = get_db().collection(config.COL_ACTIONS)
    query: Any = col
    if reg_id:
        query = query.where(filter=firestore.FieldFilter("regulation_id", "==", reg_id))
    if status:
        query = query.where(filter=firestore.FieldFilter("status", "==", status))
    actions = [d.to_dict() for d in query.stream()]
    actions.sort(key=lambda a: a.get("created_at", ""), reverse=True)
    return actions


def update_action(action_id: str, fields: dict[str, Any]) -> dict[str, Any] | None:
    fields["updated_at"] = _now()
    ref = get_db().collection(config.COL_ACTIONS).document(action_id)
    ref.update(fields)
    doc = ref.get()
    return doc.to_dict() if doc.exists else None


# --- Ingestion dedupe --------------------------------------------------------
def is_ref_seen(ref_key: str) -> bool:
    doc = get_db().collection(config.COL_SOURCES_SEEN).document(ref_key).get()
    return doc.exists


def mark_ref_seen(ref_key: str, meta: dict[str, Any]) -> None:
    meta["seen_at"] = _now()
    get_db().collection(config.COL_SOURCES_SEEN).document(ref_key).set(meta)
