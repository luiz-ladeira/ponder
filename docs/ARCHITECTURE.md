# Ponder Architecture

**Source rule.** AOP-Wiki serves only as structure (ids, adjacency, titles, level of biological
organisation, MIE/AO flags); its descriptions, evidence text, references, abstracts and ratings
never reach a prompt, a retrieval query, a stored assessment or an export. The fetch functions
blank them (`backend/sources/aopwiki/structure_only.py`), and
`tests/unit/test_aopwiki_structure_only.py` enforces it.

## System Overview

```mermaid
graph TB
    subgraph Frontend["🖥️ Frontend (React/Vite)"]
        App["App.tsx<br/>(Router & State)"]
        Setup["SetupWizard<br/>(API Keys & AOP-Wiki)"]
        Entry["KerEntry<br/>(KER Input & Filters)"]
        Progress["JobProgress<br/>(Assessment Stream)"]
        Eval["EvaluationPanel<br/>(Results & Export)"]
        Graph["NetworkGraph<br/>(KE Relationships)"]
    end

    subgraph Backend["⚙️ Backend (FastAPI + Python)"]
        Settings["Settings Manager<br/>(keys, caps, flags)"]
        API["API Routes<br/>(/evaluate, /jobs, /api/*)"]
        Retrieval["Retrieval Engine<br/>(Europe PMC Search)"]
        Assessment["Assessment Engine<br/>(LLM Loop + Topics)"]
        DB[("🗄️ DuckDB<br/>(assessments.duckdb)"]
    end

    subgraph External["🌐 External Services"]
        AOP["AOP-Wiki<br/>(KE/KER Data)"]
        EPMC["Europe PMC<br/>(Article Search)"]
        LLM["LLM provider<br/>(Anthropic now; Google / OpenAI planned)"]
        NCBI["NCBI API<br/>(Metadata)"]
    end

    subgraph Data["💾 Local Data"]
        Snapshot["AOP-Wiki Snapshot<br/>(aop-wiki-snapshot.xml)"]
        Settings_File["Settings File<br/>(data/settings.json)"]
    end

    %% Frontend flows
    App --> Setup
    App --> Entry
    App --> Progress
    App --> Eval
    Eval --> Graph

    %% Entry to Backend
    Setup -->|POST /api/settings| Settings
    Setup -->|POST /api/aopwiki/download| Retrieval
    Entry -->|GET /api/ker/{id}| API
    Entry -->|POST /api/evaluate| API
    Entry -->|GET /api/topics| API

    %% Assessment Flow
    API -->|spawn job| Assessment
    Assessment -->|retrieve| Retrieval
    Retrieval -->|query| EPMC
    Retrieval -->|fetch full-text| EPMC
    Assessment -->|grade evidence| LLM

    %% Data persistence
    Assessment -->|store results| DB
    Settings -->|save| Settings_File
    Retrieval -->|load| Snapshot

    %% Results display
    API -->|GET /evaluation/{id}| DB
    Progress -->|EventSource /jobs/{id}/stream| API
    Eval -->|display results| DB
    Graph -->|fetch topics| DB

    %% External lookups
    Assessment -->|fetch KE context| AOP
    Retrieval -->|optional metadata| NCBI
    Settings -->|download snapshot| AOP

    style Frontend fill:#e3f2fd
    style Backend fill:#f3e5f5
    style External fill:#fff3e0
    style Data fill:#e8f5e9
```

---

## User Workflow

```mermaid
sequenceDiagram
    actor User
    participant Frontend
    participant Backend as Backend/API
    participant EPMC as Europe PMC
    participant LLM as LLM provider
    participant DB as DuckDB

    rect rgb(200, 220, 255)
    Note over User,Backend: Setup (One-time)
    User->>Frontend: Enter LLM provider & NCBI keys
    Frontend->>Backend: POST /api/settings
    Backend->>Backend: Save to data/settings.json
    User->>Frontend: Download AOP-Wiki Snapshot
    Frontend->>Backend: POST /api/aopwiki/download
    Backend->>EPMC: Fetch snapshot XML
    Backend->>Backend: Save snapshot locally
    end

    rect rgb(220, 255, 220)
    Note over User,DB: Assessment Workflow
    User->>Frontend: Enter KER ID (e.g., "123")
    Frontend->>Backend: GET /api/ker/123
    Backend->>Backend: Fetch from snapshot
    Frontend->>User: Show KER preview & confirm
    
    User->>Frontend: Select topics, filters, date window
    Frontend->>Backend: POST /api/evaluate {ker_id, topics, ...}
    Backend->>Backend: Create evaluation record
    Backend->>Frontend: Return job_id
    
    Frontend->>Frontend: Show progress tracker
    loop Stream Assessment
        Backend->>EPMC: Search articles (PUB_TYPE filter; reviews excluded unless selected)
        EPMC->>Backend: Return metadata + URLs
        Backend->>EPMC: Fetch full-text XMLs
        Backend->>LLM: Grade evidence (LLM loop)
        LLM->>Backend: Assessment scores
        Backend->>DB: Store progress_log + results
        Backend->>Frontend: Stream status line
    end
    
    Backend->>Frontend: [DONE] {evaluation_id}
    end

    rect rgb(255, 240, 220)
    Note over User,DB: Results & Export
    Frontend->>DB: GET /evaluation/{id}
    DB->>Frontend: Return full evaluation
    Frontend->>User: Display report (HTML + inline scores)
    
    User->>Frontend: Select export format
    alt Export HTML Report
        Frontend->>Backend: GET /evaluation/{id}/html
        Backend->>Frontend: HTML with CSS print styles
        Frontend->>User: Download report.html
    else Export Session Log
        Frontend->>Backend: GET /evaluation/{id}/session-log
        Backend->>Frontend: Plain-text progress log
        Frontend->>User: Download session.txt
    end
    
    User->>Frontend: Click "Re-evaluate topics"
    Frontend->>Backend: POST /api/evaluation/{id}/reassess
    Backend->>Backend: Re-run PROSE + RATED + SYNTHESIS only
    Backend->>DB: Update results
    Frontend->>User: Show updated scores
    end
```

---

## Data Model

```mermaid
erDiagram
    EVALUATION ||--o{ TOPIC_RESULT : contains
    EVALUATION ||--o{ STATEMENT : contains
    TOPIC_RESULT ||--o{ RATING : has
    STATEMENT ||--o{ PASSAGE : references
    STATEMENT ||--o| STATEMENT_BANK : "banked as (origin=epmc)"

    EVALUATION {
        string id PK
        string ker_id
        string user_session
        timestamp created_at
        list topics_selected
        string article_types
        int date_window_years
        list progress_log
        string status
    }

    TOPIC_RESULT {
        string id PK
        string evaluation_id FK
        string topic_key
        string topic_kind
        string assessment_text
        timestamp updated_at
    }

    RATING {
        string id PK
        string topic_result_id FK
        string criterion
        string score
        string justification
    }

    STATEMENT {
        string id PK
        string evaluation_id FK
        string text
        string study_type
        string origin
        string reused_from_ker_id
        list supporting_passages
        int confidence
    }

    STATEMENT_BANK {
        string statement_id PK
        string evaluation_id FK
        string ker_id
        string claim
        boolean supports
        string mechanism
        string validation_status
        json payload
    }

    PASSAGE {
        string id PK
        string statement_id FK
        string article_id
        string article_title
        string snippet
        string doi
    }
```

---

## Component Interactions

```mermaid
graph LR
    subgraph Input["Input Stage"]
        Setup["⚙️ SetupWizard"]
        KER["📝 KerEntry"]
    end

    subgraph Processing["Processing"]
        Job["🔄 JobProgress"]
        Stream["📡 EventSource Stream"]
    end

    subgraph Display["Display & Export"]
        Panel["📊 EvaluationPanel"]
        Graph["🔗 NetworkGraph"]
        Export["💾 Export Options"]
    end

    Setup -->|configured| KER
    KER -->|submit| Job
    Job -->|listen| Stream
    Stream -->|update UI| Job
    Job -->|complete| Panel
    Panel <-->|select edge| Graph
    Panel -->|download| Export
    Panel -->|re-evaluate| Job

    style Input fill:#e3f2fd
    style Processing fill:#fff9c4
    style Display fill:#e8f5e9
```

---

## Filter & Evidence Pipeline

```mermaid
graph TD
    Query["User Search Query<br/>(e.g., 'regulatory signaling')"]
    
    subgraph Filters["Applied Filters"]
        PubType["Publication Type (PUB_TYPE)<br/>(Research articles by default;<br/>reviews excluded unless explicitly selected)"]
        DateWin["Date Window<br/>(e.g., 15 years; biological plausibility relaxed)"]
    end

    QueryBuild["Build EPMC Query<br/>(mechanism + PUB_TYPE incl. review-exclusion + date + OA)"]
    
    Search["Europe PMC Search<br/>(with NCBI API key if available)"]
    
    subgraph Results["Evidence Retrieved"]
        Articles["Articles<br/>(up to MAX_ARTICLES)"]
        FullTexts["Full Texts<br/>(up to MAX_FULL_TEXT)"]
        Passages["Passages<br/>(relevant to KER)"]
    end

    Bank["Statement Bank<br/>(prior grounded statements,<br/>mechanism-matched, validated preferred,<br/>up to MAX_BANK_REUSE)"]

    Assessment["LLM Assessment<br/>(configured provider and model)"]
    
    subgraph Topics["Topics Evaluated"]
        Structural["Structural<br/>(KE definitions)"]
        Prose["Prose<br/>(biological plausibility)"]
        Applicability["Applicability<br/>(domain relevance)"]
        Rated["Rated<br/>(WoE scoring)"]
        Synthesis["Synthesis<br/>(summary statements)"]
    end

    Export["Export Report<br/>(HTML + markdown + text)"]

    Query --> Filters
    Filters --> QueryBuild
    QueryBuild --> Search
    Search --> Results
    Results --> Assessment
    Bank --> Assessment
    Assessment --> Topics
    Topics --> Export

    style Filters fill:#fff9c4
    style Results fill:#e8f5e9
    style Topics fill:#f3e5f5
```

---

## Re-evaluation Flow

```mermaid
graph LR
    Eval["Completed<br/>Evaluation"]
    
    User["User clicks<br/>Re-evaluate topics"]
    
    ReRun["Backend filters topics:<br/>PROSE + RATED + SYNTHESIS only"]
    
    Reassess["Run LLM assessment<br/>on selected topics"]
    
    Update["Update evaluation record<br/>with new results"]
    
    Display["Display updated scores<br/>in EvaluationPanel"]

    Eval -->|history preserved| ReRun
    User --> ReRun
    ReRun -->|exclude STRUCTURAL + APPLICABILITY| Reassess
    Reassess -->|store in DB| Update
    Update -->|preserve article metadata| Display

    style ReRun fill:#fff9c4
    style Reassess fill:#f3e5f5
```

---

## Key Definitions

| Component | Purpose |
|-----------|---------|
| **KER (Key Event Relationship)** | Link between upstream and downstream Key Events in an AOP |
| **KE (Key Event)** | Measurable biological event in a toxicity pathway |
| **Topic Kind** | STRUCTURAL (KE definitions), PROSE (biological plausibility), APPLICABILITY (domain relevance), RATED (WoE scores), SYNTHESIS (summary statements) |
| **Passage** | Text snippet from an article supporting a statement |
| **Progress Log** | Line-by-line record of assessment steps (stored in evaluation record) |
| **Date Window** | Publication date filter; biological plausibility always searches without limit per Handbook §3G-i |
| **PUB_TYPE** | Europe PMC publication-type filter. Research articles are the default; because reviews are *also* tagged `PUB_TYPE:"Journal Article"`, the query appends `NOT (PUB_TYPE:"Review" OR "review-article" OR "Systematic Review" OR "Meta-Analysis")` whenever the user did not explicitly select a review type |
| **Study Type** | LLM classification of each *source paper* from the full text it read (Systematic review / Narrative review / Experimental in vivo·in vitro·ex vivo / In silico / Observational / Case report). Replaces the earlier opaque numeric `study_design_tier` badge; the tier is retained only as legacy metadata |
| **Statement Bank** | Cross-evaluation `statement_bank` table (PonderDB) of every originally-grounded statement, tagged validated (`accepted`) / unvalidated (`pending`); `rejected` are never reused. Acts as a second evidence *source*: when a new KER is assessed, mechanism-similar prior statements (validated preferred) are re-injected alongside the Europe PMC retrieval as `origin='bank'` seeds (`MAX_BANK_REUSE`, `BANK_REUSE_ENABLED`), each re-validated by the human for the new context |
