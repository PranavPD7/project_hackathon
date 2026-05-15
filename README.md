# AI-Powered Workflow Orchestration Platform

> Transforms meeting conversations into dynamically prioritized operational workflows using contextual memory, semantic retrieval, and adaptive scheduling intelligence.

---

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────┐
│                          USER INTERFACE                                 │
│                    Streamlit Dashboard (:8501)                           │
│  ┌───────────┬───────────┬────────┬─────────┬──────────┬──────────────┐ │
│  │ Dashboard │  Ingest   │ Tasks  │Blockers │Scheduler │Memory Search │ │
│  └─────┬─────┴─────┬─────┴───┬────┴────┬────┴─────┬────┴──────┬───────┘ │
└────────┼───────────┼─────────┼─────────┼──────────┼───────────┼─────────┘
         │           │         │         │          │           │
         ▼           ▼         ▼         ▼          ▼           ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                        FastAPI Backend (:8000)                          │
│                                                                         │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │                         API Routers                              │   │
│  │  /meetings  /tasks  /blockers  /followups  /scheduler  /memory   │   │
│  └──────────┬───────────────────────────────────────────────────────┘   │
│             │                                                           │
│  ┌──────────▼───────────────────────────────────────────────────────┐   │
│  │                        Services Layer                            │   │
│  │                                                                  │   │
│  │  ┌─────────────────┐  ┌────────────────┐  ┌──────────────────┐  │   │
│  │  │  AIProcessor    │  │ MemoryService  │  │ SchedulingEngine │  │   │
│  │  │                 │  │                │  │                  │  │   │
│  │  │ • summarize()   │  │ • store_embed()│  │ • reprioritize() │  │   │
│  │  │ • extract()     │  │ • search()     │  │ • deadline_risk()│  │   │
│  │  │ • followups()   │  │ • historical() │  │ • emergency()    │  │   │
│  │  │ • embed()       │  │ • blockers()   │  │ • recovery()     │  │   │
│  │  └────────┬────────┘  └───────┬────────┘  └──────────────────┘  │   │
│  └───────────┼───────────────────┼──────────────────────────────────┘   │
└──────────────┼───────────────────┼──────────────────────────────────────┘
               │                   │
       ┌───────▼───────┐   ┌──────▼──────────────────────────┐
       │               │   │                                  │
       ▼               ▼   ▼                                  │
┌─────────────┐  ┌──────────────┐  ┌─────────────────────────┐
│ Azure GPT-4o│  │  Local Model │  │  PostgreSQL + pgvector   │
│             │  │              │  │                           │
│ Summarize   │  │ MiniLM-L6-v2│  │ meetings, tasks, blockers │
│ Extract     │  │ (384-dim     │  │ follow_ups, schedules     │
│ Follow-ups  │  │  embeddings) │  │ transcript_embeddings     │
│ Risk Assess │  │              │  │ (vector similarity search)│
└──────┬──────┘  └──────────────┘  └─────────────────────────┘
       │                                      │
       │         via corporate proxy           │
       └──── HTTPS through proxy ──────────────┘
```

### Data Flow — What happens when you submit a transcript

```
                    ┌──────────────┐
                    │  Raw Meeting │
                    │  Transcript  │
                    └──────┬───────┘
                           │
                ┌──────────▼──────────┐
                │   1. SUMMARIZE      │ ──── Azure GPT-4o
                │   Key decisions,    │
                │   outcomes          │
                └──────────┬──────────┘
                           │
                ┌──────────▼──────────┐
                │   2. EXTRACT        │ ──── Azure GPT-4o
                │   Tasks, blockers,  │
                │   risk score        │
                └──────────┬──────────┘
                           │
                ┌──────────▼──────────┐
                │   3. STORE IN DB    │ ──── PostgreSQL
                │   meetings, tasks,  │
                │   blockers tables   │
                └──────────┬──────────┘
                           │
                ┌──────────▼──────────┐
                │   4. EMBED & INDEX  │ ──── Local ML Model
                │   384-dim vectors   │      + pgvector
                │   for semantic search│
                └──────────┬──────────┘
                           │
                ┌──────────▼──────────┐
                │   5. FOLLOW-UPS     │ ──── Azure GPT-4o
                │   escalations,      │
                │   reminders, syncs  │
                └──────────┬──────────┘
                           │
                ┌──────────▼──────────┐
                │   6. PRIORITIZE     │ ──── Scheduling Engine
                │   Score & rank all  │
                │   tasks adaptively  │
                └─────────────────────┘
```

---

## Table of Contents

- [Features](#features)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Database Schema](#database-schema)
- [Prerequisites](#prerequisites)
- [Setup From Scratch](#setup-from-scratch)
- [Running the Application](#running-the-application)
- [Testing](#testing)
- [API Endpoints](#api-endpoints)
- [How It Works](#how-it-works)
- [Scheduling Algorithm](#scheduling-algorithm)

---

## Features

- **AI-Powered Transcript Analysis** — Paste a meeting transcript, get a structured summary, tasks, blockers, and risk assessment automatically
- **Task Extraction with Priority** — GPT-4o identifies action items, assigns owners, deadlines, and priority levels (Low/Medium/High/Critical)
- **Blocker Detection** — Identifies impediments and rates their severity
- **Risk Scoring** — Each meeting gets a risk level and score (0.0–1.0) based on content analysis
- **Semantic Memory Search** — All transcripts are embedded as vectors; search by meaning, not just keywords
- **Adaptive Priority Scheduling** — A weighted formula dynamically ranks all tasks across all meetings
- **Auto-Generated Follow-ups** — Escalations, reminders, sync meetings, and notifications created automatically
- **Recurring Blocker Detection** — Identifies problems that keep appearing across sprints
- **Next Meeting Agenda** — AI generates a suggested agenda based on open tasks and blockers
- **Streamlit Dashboard** — 7-page visual interface to manage everything

---

## Tech Stack

| Component | Technology | Purpose |
|-----------|-----------|---------|
| Backend API | FastAPI | REST API with 7 routers |
| Frontend | Streamlit | Interactive dashboard (7 pages) |
| AI (Chat) | Azure OpenAI GPT-4o | Summarization, extraction, follow-ups |
| AI (Embeddings) | sentence-transformers (all-MiniLM-L6-v2) | Local 384-dim text embeddings |
| Database | PostgreSQL 16 + pgvector | Relational data + vector similarity search |
| Containerization | Docker | PostgreSQL runs in a container |
| Proxy | requests library | Routes Azure calls through corporate proxy |

---

## Project Structure

```
project_hackathon/
│
├── .env                          # Environment variables (API keys, DB config, proxy)
├── .gitignore                    # Git ignore rules
├── requirements.txt              # Python dependencies
│
├── backend/
│   ├── __init__.py
│   ├── main.py                   # FastAPI app entry point, CORS, router registration
│   ├── config.py                 # Pydantic settings, loads .env with absolute path
│   ├── database.py               # SQLAlchemy engine, session, Base, pgvector init
│   ├── schemas.py                # Pydantic request/response models
│   │
│   ├── models/                   # SQLAlchemy ORM models
│   │   ├── meeting.py            # Meeting table (title, summary, risk, transcript)
│   │   ├── task.py               # Task table (title, owner, priority, deadline)
│   │   ├── blocker.py            # Blocker table (description, severity)
│   │   ├── followup.py           # FollowUp table (type, description, assignee)
│   │   ├── schedule.py           # Schedule table (for scheduling engine)
│   │   └── embedding.py          # TranscriptEmbedding table (384-dim pgvector)
│   │
│   ├── routers/                  # FastAPI route handlers
│   │   ├── meetings.py           # /meetings — ingest transcripts, list meetings
│   │   ├── tasks.py              # /tasks — CRUD for tasks
│   │   ├── blockers.py           # /blockers — CRUD for blockers
│   │   ├── followups.py          # /followups — list/manage follow-ups
│   │   ├── scheduler.py          # /scheduler — reprioritize, emergency, recovery
│   │   ├── memory.py             # /memory — semantic search, historical context
│   │   └── graph.py              # /graph — MS Teams/Graph API integration
│   │
│   └── services/                 # Business logic
│       ├── ai_processor.py       # Azure GPT-4o calls via requests + local embeddings
│       ├── memory_service.py     # pgvector operations (store, search, context)
│       ├── scheduler.py          # Adaptive priority scoring engine
│       └── graph_client.py       # MS Graph API client (Teams integration)
│
├── frontend/
│   ├── app.py                    # Streamlit main page
│   ├── utils.py                  # API helper functions
│   └── pages/                    # Streamlit multi-page app
│       ├── 1_Dashboard.py        # Overview with metrics
│       ├── 2_Ingest_Meeting.py   # Paste transcript → process
│       ├── 3_Tasks.py            # View/manage all tasks
│       ├── 4_Blockers.py         # View/manage all blockers
│       ├── 5_Scheduler.py        # Priority scoring, emergency override, recovery
│       ├── 6_Memory_Search.py    # Semantic search across transcripts
│       └── 7_Follow_Ups.py       # View all generated follow-ups
│
└── scripts/
    ├── init_db.py                # Create tables + HNSW vector index
    ├── seed_demo.py              # Seed sample data for demo
    └── test_scenarios.py         # 4 test scenarios + endpoint validation
```

---

## Database Schema

```
┌──────────────────────┐     ┌──────────────────────┐
│      meetings        │     │       tasks           │
├──────────────────────┤     ├──────────────────────┤
│ id (UUID, PK)        │◄────│ meeting_id (FK)       │
│ title                │     │ id (UUID, PK)         │
│ source               │     │ title                 │
│ teams_meeting_id     │     │ owner                 │
│ organizer            │     │ priority              │
│ transcript_raw       │     │ deadline              │
│ summary              │     │ deadline_raw          │
│ risk_level           │     │ dependency            │
│ risk_score           │     │ status                │
│ meeting_date         │     │ priority_score        │
│ created_at           │     │ created_at            │
└──────────┬───────────┘     └──────────────────────┘
           │
           │  ┌──────────────────────┐
           ├──│      blockers        │
           │  ├──────────────────────┤
           │  │ id (UUID, PK)        │
           │  │ meeting_id (FK)      │
           │  │ description          │
           │  │ severity             │
           │  │ resolved             │
           │  │ created_at           │
           │  └──────────────────────┘
           │
           │  ┌──────────────────────┐
           ├──│     follow_ups       │
           │  ├──────────────────────┤
           │  │ id (UUID, PK)        │
           │  │ meeting_id (FK)      │
           │  │ follow_up_type       │
           │  │ description          │
           │  │ assignee             │
           │  │ due_date             │
           │  │ created_at           │
           │  └──────────────────────┘
           │
           │  ┌────────────────────────────┐
           └──│  transcript_embeddings     │
              ├────────────────────────────┤
              │ id (UUID, PK)              │
              │ meeting_id (FK)            │
              │ chunk_index                │
              │ chunk_text                 │
              │ embedding (vector(384))    │
              │ created_at                 │
              └────────────────────────────┘
```

---

## Prerequisites

- **Python 3.11+**
- **Docker Desktop** (for PostgreSQL + pgvector)
- **Azure OpenAI** access with a GPT-4o deployment
- **Git** (to clone/push the repo)

---

## Setup From Scratch

### Step 1: Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/project_hackathon.git
cd project_hackathon
```

### Step 2: Create a Python Virtual Environment

```bash
python -m venv hackenv

# Windows
.\hackenv\Scripts\activate

# macOS/Linux
source hackenv/bin/activate
```

### Step 3: Install Dependencies

```bash
pip install -r requirements.txt
pip install sentence-transformers
```

### Step 4: Start PostgreSQL with pgvector (Docker)

```bash
docker run -d \
  --name pg-workflow \
  -e POSTGRES_PASSWORD=mypassword \
  -e POSTGRES_DB=workflow_assistant \
  -p 5432:5432 \
  ankane/pgvector
```

Wait a few seconds for it to initialize, then verify:

```bash
docker ps
```

You should see `pg-workflow` running.

### Step 5: Configure Environment Variables

Create a `.env` file in the project root:

```env
# Azure OpenAI
AZURE_OPENAI_API_KEY=your_azure_openai_api_key_here
AZURE_OPENAI_ENDPOINT=https://your-resource-name.openai.azure.com/
AZURE_OPENAI_DEPLOYMENT_NAME=gpt-4o
AZURE_OPENAI_EMBEDDING_DEPLOYMENT=text-embedding-3-small
AZURE_OPENAI_API_VERSION=2024-12-01-preview

# Proxy (only if behind a corporate proxy, otherwise remove these)
HTTPS_PROXY=http://your-proxy-address:port
HTTP_PROXY=http://your-proxy-address:port
NO_PROXY=localhost,127.0.0.1

# PostgreSQL
DATABASE_URL=postgresql://postgres:mypassword@localhost:5432/workflow_assistant

# Microsoft Graph API (optional — for Teams integration)
MS_TENANT_ID=your_azure_tenant_id_here
MS_CLIENT_ID=your_azure_app_client_id_here
MS_CLIENT_SECRET=your_azure_app_client_secret_here

# Backend
BACKEND_HOST=0.0.0.0
BACKEND_PORT=8000
SECRET_KEY=change_me_to_something_random
BACKEND_URL=http://localhost:8000

# Scheduler thresholds
DEADLINE_RISK_THRESHOLD=0.75
ESCALATION_REPEAT_COUNT=2
EMERGENCY_PRIORITY_SCORE=0.90
```

### Step 6: Initialize the Database

```bash
python scripts/init_db.py
```

This creates all tables and the HNSW vector index for semantic search.

### Step 7: (Optional) Seed Demo Data

```bash
python scripts/seed_demo.py
```

Populates the database with sample meetings, tasks, blockers, and follow-ups.

---

## Running the Application

You need **three things running** simultaneously:

### Terminal 1 — PostgreSQL (Docker)

```bash
docker start pg-workflow
```

### Terminal 2 — FastAPI Backend

```bash
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

The API will be available at http://localhost:8000. Swagger docs at http://localhost:8000/docs.

### Terminal 3 — Streamlit Frontend

```bash
streamlit run frontend/app.py
```

The dashboard will open at http://localhost:8501.

---

## Testing

### Run All Test Scenarios

```bash
# If behind a proxy, set NO_PROXY first:
# Windows: $env:NO_PROXY="localhost,127.0.0.1"
# Linux/Mac: export NO_PROXY=localhost,127.0.0.1

python scripts/test_scenarios.py
```

This runs 4 test scenarios:

| # | Scenario | What It Tests |
|---|----------|---------------|
| 1 | Production Outage (P0 crisis) | High risk detection, urgent task extraction, escalation |
| 2 | Quarterly Planning (3 workstreams) | Multi-team task extraction, dependency detection, hiring blocker |
| 3 | Client Delivery (security + compliance) | Security blocker detection, compliance deadlines, chained dependencies |
| 4 | Sprint Retrospective (recurring issues) | Recurring blocker identification, improvement actions with deadlines |

After the 4 scenarios, it also tests: listing meetings, tasks, blockers, scheduler reprioritization, semantic search, and follow-ups.

### Manual API Test (curl)

```bash
curl -X POST http://localhost:8000/meetings/ingest \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Test Meeting",
    "transcript": "Alice: We need to fix the login bug by Friday. Bob: I will handle it.",
    "source": "manual",
    "organizer": "Alice",
    "meeting_date": "2026-05-15T10:00:00"
  }'
```

### Check Database Directly

```bash
docker exec -it pg-workflow psql -U postgres -d workflow_assistant

-- Inside psql:
SELECT title, risk_level, risk_score FROM meetings ORDER BY created_at DESC;
SELECT title, owner, priority FROM tasks ORDER BY priority DESC LIMIT 10;
SELECT description, severity FROM blockers;
SELECT COUNT(*) FROM transcript_embeddings;
\q
```

---

## API Endpoints

### Meetings
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/meetings/ingest` | Submit transcript → full AI pipeline |
| GET | `/meetings/` | List all meetings |
| GET | `/meetings/{id}` | Get meeting by ID |

### Tasks
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/tasks/` | List all tasks |
| PATCH | `/tasks/{id}` | Update task status/priority |

### Blockers
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/blockers/` | List all blockers |
| PATCH | `/blockers/{id}` | Mark blocker resolved |

### Follow-ups
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/followups/` | List all follow-ups |

### Scheduler
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/scheduler/reprioritize` | Recalculate priority scores for all tasks |
| POST | `/scheduler/emergency-override` | Bump a task to highest priority |
| GET | `/scheduler/deadline-risks` | Find tasks with approaching deadlines |
| GET | `/scheduler/escalate-blockers` | Detect recurring blockers |
| POST | `/scheduler/post-emergency-recovery` | Rebalance priorities after a crisis |

### Memory
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/memory/search` | Semantic search across all transcripts |
| POST | `/memory/historical-context` | Get related past meetings |

---

## How It Works

### 1. Transcript Ingestion
User pastes a raw meeting transcript (or it's fetched from MS Teams via Graph API).

### 2. AI Summarization
The transcript is sent to Azure GPT-4o, which returns a structured summary with key decisions, discussion points, and outcomes.

### 3. Structured Extraction
The same transcript is analyzed by GPT-4o to extract:
- **Tasks** — action items with owner, deadline, priority, dependencies
- **Blockers** — impediments with severity ratings
- **Risk assessment** — overall risk level (Low/Medium/High/Critical) and score (0.0–1.0)

### 4. Database Storage
All extracted data is saved to PostgreSQL with foreign key relationships linking tasks and blockers back to their source meeting.

### 5. Embedding & Memory
The transcript is split into overlapping chunks (~800 chars each). Each chunk is embedded into a 384-dimensional vector using the local `all-MiniLM-L6-v2` model. Vectors are stored in pgvector for fast cosine similarity search.

### 6. Follow-up Generation
GPT-4o takes the summary + tasks + blockers and generates actionable follow-ups: escalations, reminders, sync meetings, and notifications.

### 7. Adaptive Scheduling
The scheduling engine scores every task using a weighted formula and ranks them dynamically.

---

## Scheduling Algorithm

The priority score for each task is calculated as:

```
Priority Score = 0.35 × Urgency
               + 0.25 × Deadline Proximity
               + 0.25 × Business Impact
               + 0.15 × Dependency Weight
```

| Factor | Weight | How It's Calculated |
|--------|--------|-------------------|
| Urgency | 35% | Based on priority level: Critical=1.0, High=0.75, Medium=0.5, Low=0.25 |
| Deadline Proximity | 25% | How close the deadline is — closer deadlines score higher |
| Business Impact | 25% | Derived from meeting risk score and blocker severity |
| Dependency Weight | 15% | Tasks that block other tasks score higher |

**Special modes:**
- **Emergency Override** — Instantly sets a task's score to 0.99 and pushes it to the top
- **Post-Emergency Recovery** — After a crisis resolves, rebalances all priorities back to normal
- **Deadline Risk Detection** — Flags tasks above the risk threshold (default 0.75)
- **Recurring Blocker Escalation** — Auto-escalates blockers that appear in 2+ meetings

---

## License

MIT
