"""Central configuration for the Regulatory Change Impact Analyzer backend.

All values can be overridden via environment variables so the same image runs
locally (with `gcloud auth login --update-adc`) and on OpenShift (with the
mounted Workload Identity Federation config, exactly like openshift-api).
"""
import os

# --- GCP / Vertex AI ---------------------------------------------------------
PROJECT_ID = os.environ.get("PROJECT_ID", "hack-team-crit-ninjas")
# Vertex AI region. us-central1 has the widest Gemini / embedding availability.
LOCATION = os.environ.get("VERTEX_LOCATION", "us-central1")

# Generative + embedding models used for the RAG / impact pipeline.
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
EMBED_MODEL = os.environ.get("EMBED_MODEL", "text-embedding-005")
EMBED_DIMENSIONS = int(os.environ.get("EMBED_DIMENSIONS", "768"))

# --- Firestore ---------------------------------------------------------------
FIRESTORE_DATABASE = os.environ.get("FIRESTORE_DATABASE", "(default)")

# Firestore collection names (the lightweight knowledge graph lives here).
COL_REGULATIONS = "regulations"
COL_SECTIONS = "sections"
COL_ENTITIES = "bank_entities"        # graph nodes: processes / systems / products
COL_EDGES = "impact_edges"            # graph edges: section -> entity (impacts)
COL_ACTIONS = "action_items"          # compliance workflow items
COL_SOURCES_SEEN = "ingested_refs"    # dedupe log for scheduled pulls

# --- Impact assessment tuning ------------------------------------------------
# Cosine-similarity threshold for a section to be considered a candidate match
# against a bank entity before Gemini confirms/scores the impact.
SIMILARITY_THRESHOLD = float(os.environ.get("SIMILARITY_THRESHOLD", "0.55"))
# Max candidate entities per section passed to the (more expensive) LLM scoring.
MAX_CANDIDATES_PER_SECTION = int(os.environ.get("MAX_CANDIDATES_PER_SECTION", "5"))

# --- Misc --------------------------------------------------------------------
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()
DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
SOURCES_FILE = os.path.join(DATA_DIR, "sources.json")
BANK_CATALOG_FILE = os.path.join(DATA_DIR, "bank_catalog.json")
SAMPLE_REG_DIR = os.path.join(DATA_DIR, "sample_regulations")
