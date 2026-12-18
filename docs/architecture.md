# Regulatory Change Impact Analyzer — Architecture

AI-powered analyzer that ingests regulatory updates, identifies relevant sections,
maps their impact onto existing bank processes/systems/products, and generates
initial compliance actions.

**Stack:** Flask API (Python 3.11) · Vertex AI (Gemini 2.5 Flash + `text-embedding-005`)
· Firestore (knowledge graph) · Angular UI · OpenShift (WIF auth).

---

## 1. Component / Class Structure

```mermaid
classDiagram
    direction LR

    class Flask_App {
        +create_app()
        +GET /  (health)
        +GET /debug (WIF/ADC)
    }

    class IngestRoutes {
        +POST /api/regulations
        +POST /api/ingest/pull
    }
    class AnalysisRoutes {
        +GET /api/regulations
        +GET /api/regulations/:id
        +POST /api/regulations/:id/analyze
        +GET /api/entities
    }
    class WorkflowRoutes {
        +GET /api/actions
        +PATCH /api/actions/:id
    }

    class Ingestion {
        +ingest_document()
        +ingest_upload()
        +pull_sources()
    }
    class Parsing {
        +extract_text()
        +html_to_text()
    }
    class NlpAnalysis {
        +analyze_regulation(text)
    }
    class KnowledgeGraph {
        +cosine_similarity()
        +find_candidate_entities()
    }
    class Impact {
        +assess_impact(section, entity)
        +summarize_regulation_impact(edges)
    }
    class Actions {
        +generate_actions(reg, edge, entity)
    }
    class Pipeline {
        +analyze_regulation(reg_id)
    }
    class Vertex {
        +generate_text()
        +generate_json()
        +embed_texts()
        -_with_retry()  429/503 backoff
    }
    class FirestoreStore {
        +upsert_entity() / list_entities()
        +create_regulation() / update_regulation()
        +add_sections() / add_edges()
        +add_actions() / update_action()
        +is_ref_seen() / mark_ref_seen()
    }
    class Config {
        PROJECT_ID, LOCATION
        GEMINI_MODEL, EMBED_MODEL
        SIMILARITY_THRESHOLD
        collection names
    }

    class VertexAI {
        <<external>>
        Gemini 2.5 Flash
        text-embedding-005
    }
    class Firestore {
        <<external>>
        regulations, sections
        bank_entities, impact_edges
        action_items, ingested_refs
    }

    Flask_App --> IngestRoutes
    Flask_App --> AnalysisRoutes
    Flask_App --> WorkflowRoutes

    IngestRoutes --> Ingestion
    AnalysisRoutes --> Pipeline
    AnalysisRoutes --> FirestoreStore
    WorkflowRoutes --> FirestoreStore

    Ingestion --> Parsing
    Ingestion --> Pipeline
    Ingestion --> FirestoreStore

    Pipeline --> NlpAnalysis
    Pipeline --> KnowledgeGraph
    Pipeline --> Impact
    Pipeline --> Actions
    Pipeline --> FirestoreStore
    Pipeline --> Vertex

    NlpAnalysis --> Vertex
    Impact --> Vertex
    Actions --> Vertex
    KnowledgeGraph --> Vertex

    Vertex --> VertexAI
    FirestoreStore --> Firestore
    Ingestion ..> Config
    Vertex ..> Config
```

---

## 2. Domain Data Model

```mermaid
classDiagram
    direction LR

    class Regulation {
        +id: str
        +title: str
        +issuing_body: str
        +jurisdiction: str
        +effective_date: str
        +regulation_type: str
        +topics: list
        +status: str
        +impact_summary: obj
    }
    class Section {
        +id: str
        +regulation_id: str
        +heading: str
        +text: str
        +is_obligation: bool
        +topic: str
        +embedding: float[768]
    }
    class BankEntity {
        +id: str
        +name: str
        +type: process|system|product
        +domain: str
        +description: str
        +embedding: float[768]
    }
    class ImpactEdge {
        +regulation_id: str
        +section_id: str
        +entity_id: str
        +impacts: bool
        +impact_level: High|Medium|Low|None
        +change_type: str
        +rationale: str
        +similarity: float
    }
    class ActionItem {
        +id: str
        +regulation_id: str
        +entity_id: str
        +title: str
        +priority: str
        +owner_role: str
        +status: new|in_review|approved|dismissed|done
    }

    Regulation "1" --> "*" Section : contains
    Section "1" --> "*" ImpactEdge : matched via similarity
    BankEntity "1" --> "*" ImpactEdge : impacted by
    ImpactEdge "1" --> "*" ActionItem : recommends
    Regulation "1" --> "*" ActionItem : drives
```

---

## 3. Analysis Pipeline Flow

```mermaid
flowchart TD
    A([New regulatory update]) --> B{Ingestion source}
    B -->|File upload / text| C[POST /api/regulations]
    B -->|RSS pull EUR-Lex + FCA| D[POST /api/ingest/pull]

    D --> E{Ref seen before?<br/>sha256 dedupe}
    E -->|Yes| Z1([Skip])
    E -->|No| F

    C --> F[Parse & extract text<br/>PDF / HTML / plain]
    F --> G[Create Regulation record<br/>Firestore]
    G --> H[[Pipeline.analyze_regulation]]

    subgraph Pipeline [AI Analysis Pipeline]
        H --> I[NLP segmentation<br/>Gemini &rarr; sections + obligations]
        I --> J[Embed obligation clauses<br/>text-embedding-005 - 768d]
        J --> K[Knowledge-graph match<br/>cosine sim vs bank_entities]
        K --> L{similarity &ge; 0.55?}
        L -->|No| M[Discard candidate]
        L -->|Yes| N[Impact assessment<br/>Gemini scores High/Med/Low]
        N --> O[Persist impact_edges]
        O --> P[Aggregate overall impact summary]
        P --> Q[Generate compliance actions<br/>Gemini &rarr; action_items]
    end

    Q --> R[(Firestore<br/>edges - summary - actions)]
    R --> S[Compliance team dashboard]
    S --> T{Review action}
    T -->|approve / dismiss / assign| U[PATCH /api/actions/:id]
    U --> V([Workflow tracked to done])
```

---

## 4. End-to-End Sequence

```mermaid
sequenceDiagram
    actor User as Compliance Analyst
    participant UI as Angular UI
    participant API as Flask API
    participant PIPE as Pipeline
    participant GEM as Vertex Gemini
    participant EMB as Vertex Embeddings
    participant FS as Firestore

    User->>UI: Upload regulation
    UI->>API: POST /api/regulations
    API->>FS: create_regulation()
    API->>PIPE: analyze_regulation(reg_id)

    PIPE->>GEM: segment into sections
    GEM-->>PIPE: sections + obligations
    PIPE->>EMB: embed obligation clauses
    EMB-->>PIPE: 768-d vectors
    PIPE->>FS: list bank_entities (embeddings)
    PIPE->>PIPE: cosine similarity >= 0.55

    loop each section x candidate entity
        PIPE->>GEM: assess_impact()
        GEM-->>PIPE: level + rationale
    end
    PIPE->>FS: add_edges() + summary

    loop each impacted entity
        PIPE->>GEM: generate_actions()
        GEM-->>PIPE: action items
    end
    PIPE->>FS: add_actions()
    API-->>UI: impact summary + actions
    UI-->>User: Dashboard view

    User->>UI: Approve/assign action
    UI->>API: PATCH /api/actions/:id
    API->>FS: update_action()
```

---

## 5. Deployment Topology (OpenShift)

```mermaid
flowchart LR
    subgraph OCP[OpenShift - crit-ninjas-official]
        FE[regintel-frontend<br/>nginx + Angular dist]
        BE[regintel-api<br/>Flask + gunicorn]
        CRON[[CronJob regintel-pull<br/>every 6h]]
        WIF[[gcp-wif-config secret<br/>projected SA token]]
    end

    User((User)) -->|HTTPS edge TLS| FE
    FE -->|/api proxy| BE
    CRON -->|POST /api/ingest/pull| BE
    WIF -.mounted.-> BE

    BE -->|ADC via WIF| GCP
    subgraph GCP[Google Cloud - hack-team-crit-ninjas]
        VA[Vertex AI<br/>Gemini + embeddings]
        FSDB[(Firestore<br/>default - us-central1)]
    end
    BE --> VA
    BE --> FSDB
```
