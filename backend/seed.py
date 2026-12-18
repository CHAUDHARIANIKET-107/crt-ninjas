"""Seed script: load the bank entity catalogue (with embeddings) into Firestore
and optionally ingest the bundled sample regulations end-to-end.

Usage:
    python seed.py                # seed bank catalogue only
    python seed.py --with-samples # also ingest + analyze sample regulations

Requires ADC (`gcloud auth login --update-adc`) or the mounted WIF config.
"""
import argparse
import glob
import json
import logging
import os

import config
from services import firestore_store as store
from services import ingestion, vertex

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger("seed")


def seed_entities() -> int:
    with open(config.BANK_CATALOG_FILE, encoding="utf-8") as fh:
        entities = json.load(fh)["entities"]

    texts = [f"{e['name']} ({e['type']}). {e['description']}" for e in entities]
    logger.info("Embedding %d bank entities...", len(entities))
    embeddings = vertex.embed_texts(texts)

    for entity, emb in zip(entities, embeddings):
        entity["embedding"] = emb
        store.upsert_entity(entity)
    logger.info("Seeded %d bank entities into Firestore.", len(entities))
    return len(entities)


def seed_samples() -> int:
    files = sorted(glob.glob(os.path.join(config.SAMPLE_REG_DIR, "*.txt")))
    count = 0
    for path in files:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        title = os.path.splitext(os.path.basename(path))[0].replace("_", " ").title()
        logger.info("Ingesting + analyzing sample: %s", title)
        result = ingestion.ingest_document(
            raw_text=text, title=title, source="sample-seed")
        logger.info("  -> %s", result)
        count += 1
    return count


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--with-samples", action="store_true",
                        help="Also ingest and analyze bundled sample regulations")
    args = parser.parse_args()

    seed_entities()
    if args.with_samples:
        seed_samples()
    logger.info("Seed complete.")


if __name__ == "__main__":
    main()
