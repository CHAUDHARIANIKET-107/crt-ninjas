# RegIntel — AI-Powered Regulatory Change Impact Analyzer

Ingests regulatory updates (upload or scheduled RSS pull), uses **Vertex AI
Gemini + embeddings** to identify obligation clauses, maps them to a bank
process/system/product catalogue (a lightweight **Firestore knowledge graph**),
scores **impact**, and generates **initial compliance actions** for a review
workflow.

Architecture: Python/Flask backend + Angular frontend, deployed as two
OpenShift services (following the `openshift-api` Workload Identity Federation
pattern). Backend calls Vertex AI in `us-central1`.

```
Ingest ─▶ NLP sectioning/classification (Gemini) ─▶ embed clauses
      ─▶ retrieve candidate bank entities (cosine sim) ─▶ impact scoring (Gemini)
      ─▶ knowledge-graph edges + summary ─▶ suggested compliance actions ─▶ workflow
```

## Backend

### Local run
```powershell
cd backend
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
gcloud auth login --update-adc          # ADC for Vertex AI + Firestore
python seed.py --with-samples           # seed catalogue + ingest sample regs
python app.py                           # http://localhost:8080
```

### Key endpoints
| Method | Path | Purpose |
| ------ | ---- | ------- |
| GET  | `/` | Health / model config |
| GET  | `/debug` | WIF auth diagnostics |
| POST | `/api/regulations` | Ingest (multipart file **or** JSON `{text}`) |
| POST | `/api/ingest/pull` | Pull EUR-Lex / FCA feeds |
| GET  | `/api/regulations` | List regulations + impact summaries |
| GET  | `/api/regulations/{id}` | Sections, impact edges, actions |
| POST | `/api/regulations/{id}/analyze` | Re-run pipeline |
| GET  | `/api/entities` | Bank catalogue (graph nodes) |
| GET  | `/api/actions` | Workflow items (`?status=`, `?regulation_id=`) |
| PATCH| `/api/actions/{id}` | Update status / assignee / notes |

### Config (env)
`PROJECT_ID`, `VERTEX_LOCATION` (us-central1), `GEMINI_MODEL`
(gemini-2.5-flash), `EMBED_MODEL` (text-embedding-005), `SIMILARITY_THRESHOLD`,
`FIRESTORE_DATABASE`. See `config.py`.

## Frontend
```powershell
cd frontend
npm install
npm start          # http://localhost:4200 (proxies /api -> localhost:8080)
```

## Deploy to OpenShift
Both services build on the OpenShift internal registry and expose a Route.
Pushing to `main` triggers `.github/workflows/deploy_backend_openshift.yml` and
`deploy_frontend_openshift.yml`.

Prerequisite (backend WIF, same as `openshift-api`): the `gcp-wif-config`
secret and the projected SA-token audience must exist in the
`crit-ninjas-official` namespace so the pod's ADC resolves to the workload SA
(`roles/aiplatform.user`, `roles/datastore.user`). The backend CronJob
`regintel-pull` calls `/api/ingest/pull` every 6 hours.
