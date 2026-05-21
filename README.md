# MeetingIQ — AI-Powered Workflow Orchestration Platform

> Transforms meeting conversations into dynamically prioritized operational workflows using contextual memory, semantic retrieval, adaptive scheduling, and an agentic AI assistant that manages your calendar across Microsoft Teams and Google Calendar.

---

## System Architecture

```
┌──────────────────────────────────────────────────────────────────────────────────────────┐
│                              REACT FRONTEND  (:5175)                                     │
│                                                                                          │
│  ┌──────────┬────────┬───────┬──────────┬──────────┬──────────┬──────────┬─────────────┐  │
│  │Dashboard │ Ingest │ Tasks │ Blockers │Scheduler │ Calendar │  Teams   │   Memory    │  │
│  │  Charts  │Transcr.│ CRUD  │  Track   │ Priority │ Google   │ Outlook  │   Search    │  │
│  └────┬─────┴───┬────┴───┬───┴────┬─────┴─────┬────┴─────┬────┴────┬─────┴──────┬──────┘  │
│       │         │        │        │           │          │         │            │         │
│  ┌────┴─────────┴────────┴────────┴───────────┴──────────┴─────────┴────────────┴──────┐  │
│  │                       "Dosta" — Agentic AI Chat Overlay                             │  │
│  │  Fullscreen chat • Markdown rendering • Action execution feedback                   │  │
│  │  Can: schedule/cancel meetings, create tasks, mark done, resolve blockers           │  │
│  └─────────────────────────────────────────┬───────────────────────────────────────────┘  │
└────────────────────────────────────────────┼─────────────────────────────────────────────┘
                                             │  Axios HTTP
                                             ▼
┌──────────────────────────────────────────────────────────────────────────────────────────┐
│                              FASTAPI BACKEND  (:8000)                                    │
│                                                                                          │
│  ┌───────────────────────────────── API ROUTERS ───────────────────────────────────────┐  │
│  │                                                                                     │  │
│  │  /meetings    /tasks    /blockers    /followups    /scheduler    /memory             │  │
│  │  /chat        /calendar (Google)     /teams (Outlook)    /graph (MS Graph)           │  │
│  │  /planner     /reminders                                                            │  │
│  └──────────────────────────────────┬──────────────────────────────────────────────────┘  │
│                                     │                                                    │
│  ┌──────────────────────────────────▼──────────────────────────────────────────────────┐  │
│  │                             SERVICES LAYER                                          │  │
│  │                                                                                     │  │
│  │  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐                   │  │
│  │  │   AIProcessor    │  │  MemoryService   │  │ SchedulingEngine │                   │  │
│  │  │                  │  │                  │  │                  │                   │  │
│  │  │ • summarize()    │  │ • store_embed()  │  │ • reprioritize() │                   │  │
│  │  │ • extract()      │  │ • search()       │  │ • deadline_risk()│                   │  │
│  │  │ • followups()    │  │ • historical()   │  │ • emergency()    │                   │  │
│  │  │ • embed()        │  │ • recurring()    │  │ • recovery()     │                   │  │
│  │  │ • chat()         │  │                  │  │ • score()        │                   │  │
│  │  └────────┬─────────┘  └────────┬─────────┘  └──────────────────┘                   │  │
│  │           │                     │                                                    │  │
│  │  ┌────────┴─────────┐  ┌───────┴──────────┐  ┌──────────────────┐                   │  │
│  │  │ GoogleCalendar   │  │   MSTeams        │  │ ReminderService  │                   │  │
│  │  │                  │  │                  │  │                  │                   │  │
│  │  │ • OAuth2 flow    │  │ • MSAL auth      │  │ • check_due()    │                   │  │
│  │  │ • create_event() │  │ • create_event() │  │ • send_email()   │                   │  │
│  │  │ • Meet links     │  │ • Teams links    │  │ • Gmail API      │                   │  │
│  │  │ • focus blocks   │  │ • accept/decline │  │                  │                   │  │
│  │  └──────────────────┘  └──────────────────┘  └──────────────────┘                   │  │
│  │                                                                                     │  │
│  │  ┌──────────────────┐  ┌──────────────────┐                                         │  │
│  │  │  GraphClient     │  │ TeamDirectory    │                                         │  │
│  │  │                  │  │                  │                                         │  │
│  │  │ • Teams meetings │  │ • contact lookup │                                         │  │
│  │  │ • transcripts    │  │ • fuzzy match    │                                         │  │
│  │  │ • calendar sync  │  │ • email resolve  │                                         │  │
│  │  └──────────────────┘  └──────────────────┘                                         │  │
│  └─────────────────────────────────────────────────────────────────────────────────────┘  │
└───────────┬───────────────────────┬───────────────────────┬───────────────────────────────┘
            │                       │                       │
            ▼                       ▼                       ▼
┌───────────────────┐  ┌────────────────────────┐  ┌────────────────────────────┐
│   Azure GPT-4o    │  │   Local ML Model       │  │  PostgreSQL 16 + pgvector  │
│                   │  │                        │  │                            │
│ • Summarization   │  │  all-MiniLM-L6-v2      │  │  meetings                  │
│ • Extraction      │  │  (384-dim embeddings)  │  │  tasks                     │
│ • Chat / RAG      │  │                        │  │  blockers                  │
│ • Follow-ups      │  │  Runs locally —        │  │  follow_ups                │
│ • Agenda gen      │  │  no API calls needed   │  │  schedules                 │
│ • Action parsing  │  │                        │  │  transcript_embeddings     │
│                   │  │                        │  │  (vector similarity search) │
│ via HPE proxy     │  │                        │  │                            │
└───────────────────┘  └────────────────────────┘  └────────────────────────────┘
```

---

### Agentic RAG Pipeline — "Dosta" AI Assistant

The chat agent uses a multi-node **Agentic RAG** (Retrieval-Augmented Generation) pipeline with query enhancement, intent classification, semantic retrieval, relevance grading, and query refinement loops — all orchestrated through GPT-4o.

```
                              ┌───────────┐
                              │  __start__│
                              └─────┬─────┘
                                    │  User message + chat history
                                    ▼
                          ┌───────────────────┐
                          │  query_enhancer   │  GPT-4o rewrites the user message into a
                          │                   │  standalone search query optimized for
                          │                   │  semantic retrieval over meeting transcripts
                          └─────────┬─────────┘
                                    │
                                    ▼
                          ┌───────────────────┐
                          │  query_classifier │  GPT-4o classifies intent:
                          │                   │  'greeting' | 'off_topic' | 'task_query'
                          └───┬───────┬───────┘
                              │       │
              ┌───────────────┤       ├──────────────────┐
              │               │       │                  │
              ▼               │       ▼                  ▼
   ┌────────────────┐        │  ┌──────────────┐  ┌──────────────────┐
   │    retrieve     │        │  │ off_topic    │  │ greeting         │
   │                 │        │  │ _response    │  │ _response        │
   │ pgvector cosine │        │  │              │  │                  │
   │ similarity      │        │  │ "That's      │  │ Warm greeting +  │
   │ search (top-3)  │        │  │  outside my  │  │ "I can help with │
   └───────┬─────────┘        │  │  expertise"  │  │  scheduling..."  │
           │                  │  └──────┬───────┘  └────────┬─────────┘
           ▼                  │         │                   │
  ┌──────────────────┐        │         │                   │
  │ retrieval_grader │        │         │                   │
  │                  │        │         │                   │
  │ GPT-4o scores    │        │         │                   │
  │ each doc for     │        │         │                   │
  │ relevance        │        │         │                   │
  └──┬───────────┬───┘        │         │                   │
     │           │            │         │                   │
     │ relevant  │ not relevant         │                   │
     │           ▼            │         │                   │
     │  ┌──────────────┐      │         │                   │
     │  │ refine_query │      │         │                   │
     │  │              │      │         │                   │
     │  │ GPT-4o       │      │         │                   │
     │  │ rewrites with│      │         │                   │
     │  │ synonyms &   │      │         │                   │
     │  │ broader terms│      │         │                   │
     │  └──────┬───────┘      │         │                   │
     │         │              │         │                   │
     │         └──► retrieve ─┘         │                   │
     │              (retry once)        │                   │
     │                                  │                   │
     ▼                                  │                   │
┌─────────────────────────────────────┐ │                   │
│          generate_answer            │◄┘                   │
│                                     │◄────────────────────┘
│  Build rich context:                │
│  • User's tasks + all team tasks    │
│  • Active blockers                  │
│  • Meeting history & graded docs    │
│  • Google Calendar events (7 days)  │
│  • Teams/Outlook events (7 days)    │
│  • Team directory (emails, roles)   │
│                                     │
│  GPT-4o generates response          │
│  + optional JSON action blocks      │
└──────────────┬──────────────────────┘
               │
         ┌─────┴──────┐
         │ Has actions?│
         └─────┬──────┘
           yes │         no → return text response
               ▼
  ┌─────────────────────────┐
  │    Execute Actions      │
  │    (with conflict       │  schedule_meeting  → Google Calendar / Teams
  │     detection)          │  cancel_meeting    → delete event
  │                         │  focus_block       → create focus time
  │                         │  mark_done         → update task status
  │                         │  create_task       → insert new task
  │                         │  resolve_blocker   → mark resolved
  │                         │  reschedule_meeting→ move to new time
  │                         │  smart_replan      → full day replan
  └────────────┬────────────┘
               │
               ▼
  ┌─────────────────────────┐
  │  Email Briefing         │  Auto-sends schedule briefing via Gmail
  │  (on schedule changes)  │  when meetings/focus blocks are created
  └────────────┬────────────┘
               │
               ▼
         ┌───────────┐
         │  __end__  │  Return AI response + human-readable action results
         └───────────┘  "✓ Meeting scheduled — API Design Review"
```

---

### Meeting Ingestion Pipeline

```
 Raw Transcript (manual paste or MS Teams Graph API)
      │
      ├──────────────────────────────┐
      ▼                              ▼
┌──────────────┐           ┌──────────────────┐
│ 1. SUMMARIZE │ GPT-4o    │ 2. EXTRACT       │ GPT-4o
│ Key decisions│           │ Tasks, blockers,  │
│ & outcomes   │           │ risk score/level  │
└──────┬───────┘           └────────┬──────────┘
       │                            │
       └────────────┬───────────────┘
                    ▼
          ┌──────────────────┐
          │ 3. STORE IN DB   │  PostgreSQL
          │ meeting + tasks  │  with FK relationships
          │ + blockers       │
          └────────┬─────────┘
                   │
          ┌────────▼─────────┐
          │ 4. EMBED & INDEX │  MiniLM-L6-v2 (local)
          │ 800-char chunks  │  384-dim vectors
          │ → pgvector HNSW  │  cosine similarity
          └────────┬─────────┘
                   │
          ┌────────▼─────────┐
          │ 5. FOLLOW-UPS    │  GPT-4o
          │ escalations,     │  auto-generated actions
          │ reminders, syncs │
          └────────┬─────────┘
                   │
          ┌────────▼─────────┐
          │ 6. PRIORITIZE    │  Scheduling Engine
          │ Score & rank all │  4-factor weighted formula
          │ tasks adaptively │
          └──────────────────┘
```

---

### Priority Scoring Engine

```
  Priority Score = 0.35 × Urgency + 0.25 × Deadline + 0.25 × Impact + 0.15 × Dependency

  ┌─────────────────┐  ┌──────────────────────┐  ┌─────────────────┐  ┌──────────────────┐
  │    URGENCY       │  │  DEADLINE PROXIMITY  │  │  BUSINESS IMPACT│  │ DEPENDENCY WEIGHT│
  │    (35%)         │  │  (25%)               │  │  (25%)          │  │ (15%)            │
  ├─────────────────┤  ├──────────────────────┤  ├─────────────────┤  ├──────────────────┤
  │ Critical → 1.0  │  │ Overdue    → 1.0     │  │ priority level  │  │ Has blocker→ 0.4 │
  │ High     → 0.75 │  │ ≤ 24h      → 0.95    │  │ + escalation    │  │ No blocker → 0.8 │
  │ Medium   → 0.5  │  │ ≤ 3 days   → 0.8     │  │   bonus         │  │                  │
  │ Low      → 0.25 │  │ ≤ 1 week   → 0.5     │  │ (capped at 1.0) │  │                  │
  │                  │  │ No deadline→ 0.3     │  │                 │  │                  │
  └──────────────────┘  └──────────────────────┘  └─────────────────┘  └──────────────────┘
```

---

### Multi-Agent Orchestration — 16 LLM Agents

MeetingIQ operates as a **cooperative multi-agent system** — 16 specialized LLM agents (GPT-4o) and 6 code/ML agents work together across four pipelines. No single monolithic prompt; each agent has a narrow role, tight temperature, and structured I/O.

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                          MULTI-AGENT ORCHESTRATION MAP                                  │
│                        16 LLM Agents + 6 Code/ML Agents                                 │
└─────────────────────────────────────────────────────────────────────────────────────────┘

 ════════════════════════════════════════════════════════════════════════════════════════
  PIPELINE 1 — MEETING INGESTION  (triggered on transcript upload)
 ════════════════════════════════════════════════════════════════════════════════════════

  Raw Transcript
       │
       ├──────────────────────────────────────────────┐
       ▼                                              ▼
  ┌─────────────────┐                        ┌──────────────────────┐
  │ Agent 1          │                        │ Agent 2               │
  │ SUMMARIZER       │                        │ STRUCTURED EXTRACTOR  │
  │ T=0.2            │                        │ T=0.2                 │
  │                  │                        │                       │
  │ transcript →     │                        │ transcript →          │
  │ 250-word summary │                        │ {tasks[], blockers[], │
  │ decisions, themes│                        │  risk_level, score}   │
  └────────┬─────────┘                        └───────────┬───────────┘
           │                                              │
           │              ┌───────────────────────────────┘
           │              │
           ▼              ▼
  ┌──────────────────────────┐        ┌──────────────────────┐
  │ Agent 3                   │        │ Agent 5               │
  │ FOLLOW-UP GENERATOR       │        │ RISK ANALYST          │
  │ T=0.2                     │        │ T=0.2                 │
  │                           │        │                       │
  │ summary + tasks + blockers│        │ transcript + history →│
  │ → follow-up actions[]     │        │ risks, likelihood,    │
  │   (sync, escalation,      │        │ impact, mitigations   │
  │    reminder, email)       │        └───────────────────────┘
  └───────────────────────────┘
           │
           ▼
  ┌──────────────────────┐        ┌──────────────────────┐
  │ Agent 4               │        │ [ML] EMBEDDER         │
  │ AGENDA GENERATOR      │        │ MiniLM-L6-v2 (local) │
  │ T=0.3                 │        │                       │
  │                       │        │ transcript chunks →   │
  │ open tasks + blockers │        │ 384-dim vectors →     │
  │ → next meeting agenda │        │ pgvector HNSW index   │
  └───────────────────────┘        └───────────────────────┘


 ════════════════════════════════════════════════════════════════════════════════════════
  PIPELINE 2 — AGENTIC RAG CHAT  ("Dosta" assistant, triggered on user message)
 ════════════════════════════════════════════════════════════════════════════════════════

  User Message + Chat History (last 10 turns)
       │
       ▼
  ┌─────────────────┐
  │ Agent 6          │
  │ QUERY ENHANCER   │         Rewrites user message into optimal
  │ T=0.0            │◄─────── search query for pgvector retrieval
  └────────┬─────────┘
           │
           ▼
  ┌─────────────────┐
  │ Agent 7          │
  │ QUERY CLASSIFIER │         Routes to one of three paths:
  │ T=0.0            │         greeting | off_topic | task_query
  └──┬─────┬────┬────┘
     │     │    │
     │     │    └───────────────────────────────┐
     │     │                                    │
     │     ▼                                    ▼
     │  ┌─────────────────┐          ┌─────────────────┐
     │  │ Agent 10         │          │ Agent 11         │
     │  │ GREETING HANDLER │          │ OFF-TOPIC HANDLER│
     │  │ T=0.5            │          │ T=0.3            │
     │  │ → warm greeting  │          │ → polite redirect│
     │  └────────┬─────────┘          └────────┬─────────┘
     │           │                             │
     │           └──────────┐  ┌───────────────┘
     │                      ▼  ▼
     ▼                ┌──────────────┐
  [ML] pgvector       │ Agent 12      │
  cosine search ──►   │ MAIN CHATBOT  │◄── Enriched context:
  (top-3 docs)        │ T=0.2         │    • tasks + blockers
     │                │               │    • calendar events (7d)
     ▼                │  Generates:   │    • team directory
  ┌─────────────────┐ │  • response   │    • meeting history
  │ Agent 8          │ │  • action JSON│    • graded documents
  │ RETRIEVAL GRADER │ └──────┬───────┘
  │ T=0.0            │        │
  │                  │        ▼
  │ relevant? ──yes──┤   ┌──────────────────────┐
  │             │    │   │ [Code] ACTION EXECUTOR│   schedule_meeting
  │             no   │   │ calendar + DB ops     │   cancel_meeting
  │             │    │   └──────────┬────────────┘   create_task
  │             ▼    │              │                 mark_done
  │ ┌───────────────┐│              ▼                 focus_block
  │ │ Agent 9       ││   ┌──────────────────────┐    reschedule
  │ │ QUERY REFINER ││   │ [Code] EMAIL BRIEFING│    resolve_blocker
  │ │ T=0.1         ││   │ Gmail API            │    smart_replan
  │ │ → retry search││   │ schedule summary     │
  │ └───────┬───────┘│   └──────────────────────┘
  │         └► retry │
  └──────────────────┘


 ════════════════════════════════════════════════════════════════════════════════════════
  PIPELINE 3 — PLANNING  (triggered from Planner page or smart_replan action)
 ════════════════════════════════════════════════════════════════════════════════════════

  ┌────────────────────────────────────────────────────────────┐
  │                    PLANNING AGENTS                         │
  │                                                            │
  │  ┌─────────────────┐  ┌─────────────────┐                 │
  │  │ Agent 13         │  │ Agent 14         │                 │
  │  │ DAILY PLANNER    │  │ WEEKLY PLANNER   │                 │
  │  │ T=0.2            │  │ T=0.2            │                 │
  │  │                  │  │                  │                 │
  │  │ tasks + hours →  │  │ tasks + hours →  │                 │
  │  │ time-blocked     │  │ Mon-Fri plan     │                 │
  │  │ daily schedule   │  │ with priorities  │                 │
  │  └──────────────────┘  └──────────────────┘                 │
  │                                                            │
  │  ┌─────────────────────────────────────────────────┐       │
  │  │ Agent 15                                         │       │
  │  │ SMART REPLANNER (dependency-aware)               │       │
  │  │ T=0.2                                            │       │
  │  │                                                  │       │
  │  │ schedule change + tasks + deps + calendar →      │       │
  │  │ impact analysis + risk warnings + new plan       │       │
  │  │                                                  │       │
  │  │ ◄── triggered by Agent 12 (chat) when user says  │       │
  │  │     "replan my day" or after meeting changes      │       │
  │  └─────────────────────────────────────────────────┘       │
  └────────────────────────────────────────────────────────────┘


 ════════════════════════════════════════════════════════════════════════════════════════
  PIPELINE 4 — EMERGENCY OVERRIDE  (triggered from Scheduler page)
 ════════════════════════════════════════════════════════════════════════════════════════

  Emergency Request (reason + task IDs + meeting details)
       │
       ▼
  ┌──────────────────────────┐
  │ [Code] PRIORITY SCORER   │     Sets emergency task score → 0.99
  │ Weighted formula engine  │     Bumps to top of all priorities
  └────────────┬─────────────┘
               │
               ▼
  ┌──────────────────────────┐
  │ [Code] CALENDAR FETCH    │     Pulls Google/Teams events
  │ Real calendar events     │     for conflict detection
  └────────────┬─────────────┘
               │
               ▼
  ┌──────────────────────────┐
  │ Agent 16                  │
  │ EMERGENCY RESTRUCTURER   │     AI restructures entire schedule:
  │ T=0.2                    │     • cancels non-critical meetings
  │                          │     • reschedules conflicting events
  │ emergency tasks +        │     • creates focus blocks
  │ calendar events +        │     • flags deadline risks
  │ current tasks →          │
  │ {actions[], risks[]}     │
  └────────────┬─────────────┘
               │
               ├────────────────────────┐
               ▼                        ▼
  ┌──────────────────────┐   ┌──────────────────────┐
  │ [Code] CALENDAR OPS  │   │ [Code] EMAIL BRIEFING│
  │ Execute cancel/       │   │ Gmail emergency      │
  │ reschedule/focus on  │   │ schedule change      │
  │ real Google/Teams    │   │ notification         │
  └──────────────────────┘   └──────────────────────┘


 ════════════════════════════════════════════════════════════════════════════════════════
  CROSS-PIPELINE AGENT INTERACTIONS
 ════════════════════════════════════════════════════════════════════════════════════════

  Agent 12 (Main Chatbot)
       │
       ├──► invokes Agent 15 (Smart Replanner) via "smart_replan" action
       │
       ├──► uses output of Agents 1-5 (stored summaries, tasks, risks)
       │    for RAG context retrieval
       │
       ├──► triggers [Code] Action Executor → real calendar ops
       │
       └──► triggers [Code] Email Briefing after schedule changes

  Agent 16 (Emergency Restructurer)
       │
       └──► outputs feed into same [Code] Calendar Ops + Email Briefing
            used by Agent 12, ensuring consistent execution

  [ML] Embedder
       │
       └──► vectors created by Agents 1-2 are searched by Agent 8
            (Retrieval Grader) during RAG pipeline


 ════════════════════════════════════════════════════════════════════════════════════════
  COMPLETE AGENT INVENTORY
 ════════════════════════════════════════════════════════════════════════════════════════

  LLM Agents (GPT-4o via Azure OpenAI):
  ┌────┬────────────────────────┬──────────────────┬───────┬─────────────────────────────┐
  │ #  │ Agent                  │ File             │ Temp  │ I/O                         │
  ├────┼────────────────────────┼──────────────────┼───────┼─────────────────────────────┤
  │  1 │ Summarizer             │ ai_processor.py  │ 0.2   │ transcript → summary        │
  │  2 │ Structured Extractor   │ ai_processor.py  │ 0.2   │ transcript → tasks/blockers │
  │  3 │ Follow-up Generator    │ ai_processor.py  │ 0.2   │ summary → action items      │
  │  4 │ Agenda Generator       │ ai_processor.py  │ 0.3   │ tasks → next meeting agenda │
  │  5 │ Risk Analyst           │ ai_processor.py  │ 0.2   │ transcript → risk report    │
  │  6 │ Query Enhancer         │ chat.py          │ 0.0   │ message → search query      │
  │  7 │ Query Classifier       │ chat.py          │ 0.0   │ message → intent label      │
  │  8 │ Retrieval Grader       │ chat.py          │ 0.0   │ docs → relevance scores     │
  │  9 │ Query Refiner          │ chat.py          │ 0.1   │ failed query → retry query  │
  │ 10 │ Greeting Handler       │ chat.py          │ 0.5   │ greeting → warm response    │
  │ 11 │ Off-Topic Handler      │ chat.py          │ 0.3   │ off-topic → redirect        │
  │ 12 │ Main Chatbot (RAG)     │ chat.py          │ 0.2   │ context → reply + actions   │
  │ 13 │ Daily Planner          │ planner.py       │ 0.2   │ tasks → daily time-blocks   │
  │ 14 │ Weekly Planner         │ planner.py       │ 0.2   │ tasks → Mon-Fri plan        │
  │ 15 │ Smart Replanner        │ planner.py       │ 0.2   │ change → restructured plan  │
  │ 16 │ Emergency Restructurer │ scheduler.py     │ 0.2   │ emergency → cancel/replan   │
  └────┴────────────────────────┴──────────────────┴───────┴─────────────────────────────┘

  Code/ML Agents (no LLM calls):
  ┌────┬────────────────────────┬──────────────────────────────────────────────────────────┐
  │ #  │ Agent                  │ What it does                                             │
  ├────┼────────────────────────┼──────────────────────────────────────────────────────────┤
  │ 17 │ Embedder (MiniLM)      │ Local 384-dim vectors, no API call                       │
  │ 18 │ Priority Scorer        │ 4-factor weighted formula (code only)                    │
  │ 19 │ Deadline Risk Detector │ Threshold scanner for at-risk tasks                      │
  │ 20 │ Recurring Blocker Det. │ pgvector cosine similarity across meetings               │
  │ 21 │ Action Executor        │ Runs calendar/task/blocker operations                    │
  │ 22 │ Email Briefing         │ Gmail API sender for schedule notifications              │
  └────┴────────────────────────┴──────────────────────────────────────────────────────────┘

  Total: 16 LLM agents + 6 code/ML agents = 22 cooperative agents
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
- [API Endpoints](#api-endpoints)
- [Scheduling Algorithm](#scheduling-algorithm)

---

## Features

### Core Intelligence
- **AI-Powered Transcript Analysis** — Paste a meeting transcript or pull from MS Teams; get structured summary, tasks, blockers, and risk assessment
- **Smart Task Extraction** — GPT-4o identifies action items with owners, explicit deadlines only (no hallucinated dates), and priority levels
- **Blocker Detection** — Identifies impediments, rates severity, tracks recurrence across meetings
- **Risk Scoring** — Each meeting gets a risk level (Low/Medium/High/Critical) and score (0.0–1.0)
- **Semantic Memory Search** — All transcripts embedded as 384-dim vectors; search by meaning via pgvector

### Agentic Assistant — "Dosta"
- **Fullscreen Chat Overlay** — Always-available AI assistant with markdown rendering
- **Calendar Management** — Schedule, cancel, and reschedule meetings across Google Calendar and Microsoft Teams
- **Task Operations** — Create tasks, mark done, resolve blockers — all from natural language
- **Conflict Detection** — Checks existing calendar events before scheduling
- **Action Feedback** — Human-readable success/failure messages for every operation

### Scheduling & Planning
- **Adaptive Priority Scoring** — 4-factor weighted formula dynamically ranks all tasks
- **Emergency Override** — Instantly elevate critical tasks to top priority
- **Deadline Risk Detection** — Auto-flag tasks approaching deadlines
- **AI Daily/Weekly Planner** — Personalized schedules generated by GPT-4o

### Integrations
- **Microsoft Teams / Outlook** — OAuth2 via MSAL, calendar CRUD, accept/decline/tentative, organizer-aware UI
- **Google Calendar** — OAuth2, event CRUD, Google Meet link generation, focus blocks
- **Gmail Reminders** — Automated HTML email alerts for approaching deadlines
- **MS Graph API** — Pull Teams meeting transcripts directly

---

## Tech Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| Frontend | React 18 + Vite 6 | SPA with 11 pages, Axios, Recharts, Lucide icons |
| Chat UI | react-markdown | Markdown rendering in Dosta chat bubbles |
| Backend API | FastAPI 0.111 | REST API with 12 routers |
| ORM | SQLAlchemy 2.0 | Database models and query layer |
| AI (Chat/Extract) | Azure OpenAI GPT-4o | Summarization, extraction, agentic chat, follow-ups |
| AI (Embeddings) | sentence-transformers MiniLM-L6-v2 | Local 384-dim text embeddings (no API call) |
| Database | PostgreSQL 16 + pgvector | Relational data + vector similarity search (HNSW index) |
| Auth (Google) | OAuth2 + google-auth | Calendar and Gmail integration |
| Auth (Microsoft) | MSAL | Teams/Outlook calendar integration |
| Scheduling | APScheduler 3.10 | Background job scheduling |
| Proxy | requests | Routes Azure OpenAI calls through corporate proxy |

---

## Project Structure

```
project_hackathon/
│
├── .env                              # API keys, DB config, proxy, OAuth credentials
├── .gitignore
├── requirements.txt                  # Python dependencies
├── oauth_bridge.py                   # OAuth callback handler
│
├── backend/
│   ├── main.py                       # FastAPI app, CORS, router registration
│   ├── config.py                     # Pydantic settings from .env
│   ├── database.py                   # SQLAlchemy engine, session, pgvector init
│   ├── schemas.py                    # Pydantic request/response models
│   │
│   ├── models/                       # SQLAlchemy ORM models
│   │   ├── meeting.py                #   meetings table
│   │   ├── task.py                   #   tasks table (priority_score, deadline, status)
│   │   ├── blocker.py                #   blockers table (severity, is_recurring)
│   │   ├── followup.py               #   follow_ups table (type, assignee, due_date)
│   │   ├── schedule.py               #   schedules table (time blocks, emergency flags)
│   │   └── embedding.py              #   transcript_embeddings (Vector(384), pgvector)
│   │
│   ├── routers/                      # API route handlers (12 routers)
│   │   ├── meetings.py               #   /meetings — ingest pipeline, CRUD, clear DB
│   │   ├── tasks.py                  #   /tasks — CRUD, status updates, filtering
│   │   ├── blockers.py               #   /blockers — tracking, recurrence, resolve
│   │   ├── followups.py              #   /followups — list, mark sent
│   │   ├── scheduler.py              #   /scheduler — reprioritize, emergency, recovery
│   │   ├── memory.py                 #   /memory — semantic search, recurring blockers
│   │   ├── chat.py                   #   /chat — agentic RAG chatbot with action execution
│   │   ├── calendar.py               #   /calendar — Google Calendar OAuth + event CRUD
│   │   ├── teams.py                  #   /teams — MS Teams/Outlook OAuth + event CRUD
│   │   ├── graph.py                  #   /graph — MS Graph API (Teams transcripts)
│   │   ├── planner.py                #   /planner — AI daily/weekly schedule generation
│   │   └── reminders.py              #   /reminders — deadline check + Gmail alerts
│   │
│   └── services/                     # Business logic (8 services)
│       ├── ai_processor.py           #   Azure GPT-4o (summarize, extract, chat, embed)
│       ├── memory_service.py         #   pgvector ops (store, search, recurring blockers)
│       ├── scheduler.py              #   Priority scoring engine (4-factor formula)
│       ├── google_calendar.py        #   Google Calendar OAuth2 + event management
│       ├── ms_teams.py               #   MS Teams/Outlook OAuth + calendar management
│       ├── graph_client.py           #   MS Graph API client (meetings, transcripts)
│       ├── reminder_service.py       #   Deadline detection + Gmail HTML email alerts
│       └── team_directory.py         #   JSON contact lookup + fuzzy name matching
│
├── frontend-react/                   # React 18 + Vite SPA
│   └── src/
│       ├── App.jsx                   #   Router + auth context
│       ├── main.jsx                  #   Vite entry point
│       ├── lib/
│       │   └── api.js                #   Axios instance (base URL config)
│       ├── components/
│       │   ├── Layout.jsx            #   Sidebar navigation + user info
│       │   ├── FloatingChat.jsx      #   "Dosta" fullscreen chat overlay
│       │   └── StatCard.jsx          #   Reusable KPI card
│       ├── pages/
│       │   ├── DashboardPage.jsx     #   KPI overview, PieChart, BarChart, urgent tasks
│       │   ├── IngestPage.jsx        #   Upload transcripts (manual / Teams Graph API)
│       │   ├── TasksPage.jsx         #   Task list, filters, inline edit, manual create
│       │   ├── BlockersPage.jsx      #   Active blockers, severity, resolve action
│       │   ├── FollowupsPage.jsx     #   Auto-generated follow-ups, mark sent
│       │   ├── SchedulerPage.jsx     #   Priority scoring, emergency override, risks
│       │   ├── CalendarPage.jsx      #   Google Calendar OAuth + event management
│       │   ├── TeamsCalendarPage.jsx  #   Teams/Outlook events, accept/decline
│       │   ├── MemoryPage.jsx        #   Semantic search, recurring blocker detection
│       │   ├── AssistantPage.jsx     #   Standalone AI chat page
│       │   └── AuthCallback.jsx      #   OAuth callback handler
│       └── styles/
│           └── theme.css             #   Dark green/gold enterprise theme
│
├── demo/
│   ├── load_transcripts.py           # Bulk-load demo transcripts
│   └── transcripts/                  # Sample meeting transcripts (5 files)
│
└── scripts/
    ├── init_db.py                    # Create tables + HNSW vector index
    ├── seed_demo.py                  # Seed sample data
    └── test_scenarios.py             # 4 test scenarios + endpoint validation
```

---

## Database Schema

```
┌───────────────────────────┐        ┌───────────────────────────┐
│        meetings           │        │          tasks            │
├───────────────────────────┤        ├───────────────────────────┤
│ id            UUID PK     │◄───┐   │ id            UUID PK     │
│ title         VARCHAR     │    │   │ meeting_id    UUID FK ────┘
│ source        VARCHAR     │    │   │ title         VARCHAR     │
│ teams_meeting_id VARCHAR  │    │   │ owner         VARCHAR     │
│ organizer     VARCHAR     │    │   │ priority      ENUM        │
│ transcript_raw TEXT       │    │   │ priority_score FLOAT      │ ← computed
│ summary       TEXT        │    │   │ deadline_raw  VARCHAR     │
│ risk_level    ENUM        │    │   │ deadline      DATETIME    │ ← parsed
│ risk_score    FLOAT       │    │   │ dependency    VARCHAR     │
│ meeting_date  DATETIME    │    │   │ status        ENUM        │
│ created_at    DATETIME    │    │   │ created_at    DATETIME    │
└───────────────────────────┘    │   └───────────────────────────┘
                                 │
     ┌───────────────────────────┼───────────────────────────┐
     │                           │                           │
     ▼                           ▼                           ▼
┌────────────────────┐  ┌────────────────────┐  ┌──────────────────────────┐
│     blockers       │  │    follow_ups      │  │  transcript_embeddings   │
├────────────────────┤  ├────────────────────┤  ├──────────────────────────┤
│ id        UUID PK  │  │ id        UUID PK  │  │ id          UUID PK      │
│ meeting_id UUID FK │  │ meeting_id UUID FK │  │ meeting_id  UUID FK      │
│ description TEXT   │  │ follow_up_type ENUM│  │ chunk_index INT          │
│ severity   ENUM    │  │ description TEXT   │  │ chunk_text  TEXT         │
│ is_recurring BOOL  │  │ assignee   VARCHAR │  │ embedding   Vector(384) │ ← pgvector
│ recurrence_count   │  │ due_date   DATE    │  │ topic_tag   VARCHAR     │
│ resolved  DATETIME │  │ is_sent   DATETIME │  │ created_at  DATETIME    │
│ created_at DATETIME│  │ created_at DATETIME│  └──────────────────────────┘
└────────────────────┘  └────────────────────┘

┌───────────────────────────┐
│        schedules          │
├───────────────────────────┤
│ id              UUID PK   │
│ task_id         UUID FK   │
│ scheduled_start DATETIME  │
│ scheduled_end   DATETIME  │
│ is_emergency    BOOL      │
│ override_reason TEXT      │
│ status          ENUM      │
│ created_at      DATETIME  │
└───────────────────────────┘
```

---

## API Endpoints

### Meeting Ingestion
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/meetings/ingest` | Submit transcript → full AI pipeline (summarize → extract → embed → follow-ups) |
| GET | `/meetings/` | List all meetings |
| GET | `/meetings/{id}` | Get meeting by ID with tasks, blockers |
| GET | `/meetings/{id}/agenda` | AI-generated next meeting agenda |
| DELETE | `/meetings/clear` | Clear entire database (demo reset) |

### Tasks
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/tasks/` | List all tasks (filterable by status, owner, priority) |
| POST | `/tasks/` | Create a new task manually |
| PATCH | `/tasks/{id}` | Update task status/priority/deadline |
| DELETE | `/tasks/{id}` | Delete a task |

### Blockers
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/blockers/` | List all blockers |
| POST | `/blockers/` | Create a blocker |
| PATCH | `/blockers/{id}/resolve` | Mark blocker resolved |

### Follow-ups
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/followups/` | List all follow-ups |
| PATCH | `/followups/{id}/mark-sent` | Mark follow-up as sent |

### Scheduler
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/scheduler/reprioritize` | Recalculate priority scores for all tasks |
| POST | `/scheduler/emergency-override` | Bump task to 0.99 priority |
| POST | `/scheduler/post-emergency-recovery` | Rebalance all priorities |
| GET | `/scheduler/deadline-risks` | Find at-risk tasks (score > threshold) |

### Agentic Chat
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/chat/` | Send message → AI response + optional action execution |

### Google Calendar
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/calendar/auth-url` | Start Google OAuth2 flow |
| POST | `/calendar/callback` | Handle OAuth callback |
| GET | `/calendar/events` | List upcoming events (7 days) |
| POST | `/calendar/events` | Create event with Google Meet link |
| DELETE | `/calendar/events/{id}` | Delete an event |

### Microsoft Teams / Outlook
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/teams/auth-url` | Start Microsoft OAuth2 flow |
| POST | `/teams/callback` | Handle MSAL callback |
| GET | `/teams/events` | List Outlook calendar events (7 days) |
| POST | `/teams/events` | Create event with Teams meeting link |
| DELETE | `/teams/events/{id}` | Delete an event |
| POST | `/teams/events/respond` | Accept/decline/tentative response |

### Memory Search
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/memory/search` | Semantic search across all transcripts |
| POST | `/memory/recurring-blockers` | Detect recurring issues via embedding similarity |
| GET | `/memory/context` | Historical context string for AI prompts |

### AI Planner
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/planner/my-plan` | AI-generated daily schedule |
| POST | `/planner/weekly-plan` | AI-generated weekly plan |

### Reminders
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/reminders/check` | Find tasks with approaching/overdue deadlines |
| POST | `/reminders/send` | Send Gmail HTML email reminders |

---

## Prerequisites

- **Python 3.11+**
- **Node.js 18+** (for React frontend)
- **Docker Desktop** (for PostgreSQL + pgvector)
- **Azure OpenAI** access with a GPT-4o deployment
- **Git**

---

## Setup From Scratch

### 1. Clone & Environment

```bash
git clone https://github.com/YOUR_USERNAME/project_hackathon.git
cd project_hackathon

# Python virtual environment
python -m venv hackenv
.\hackenv\Scripts\activate          # Windows
# source hackenv/bin/activate       # macOS/Linux

pip install -r requirements.txt
```

### 2. React Frontend

```bash
cd frontend-react
npm install
cd ..
```

### 3. PostgreSQL with pgvector

```bash
docker run -d \
  --name pg-workflow \
  -e POSTGRES_PASSWORD=mypassword \
  -e POSTGRES_DB=workflow_assistant \
  -p 5432:5432 \
  ankane/pgvector
```

### 4. Configure `.env`

```env
# Azure OpenAI
AZURE_OPENAI_API_KEY=your_key
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_OPENAI_DEPLOYMENT_NAME=gpt-4o
AZURE_OPENAI_API_VERSION=2024-12-01-preview

# Proxy (if behind corporate proxy)
HTTPS_PROXY=http://proxy:port
HTTP_PROXY=http://proxy:port

# PostgreSQL
DATABASE_URL=postgresql://postgres:mypassword@localhost:5432/workflow_assistant

# Microsoft Graph / Teams (optional)
MS_TENANT_ID=your_tenant_id
MS_CLIENT_ID=your_client_id
MS_CLIENT_SECRET=your_client_secret

# Google Calendar / Gmail (optional)
GOOGLE_CLIENT_ID=your_google_client_id
GOOGLE_CLIENT_SECRET=your_google_client_secret

# App
SECRET_KEY=change_me
BACKEND_URL=http://localhost:8000
```

### 5. Initialize Database

```bash
python scripts/init_db.py
```

---

## Running the Application

Three processes running simultaneously:

```bash
# Terminal 1 — Database
docker start pg-workflow

# Terminal 2 — Backend API
$env:PYTHONPATH = "."
uvicorn backend.main:app --host 0.0.0.0 --port 8000

# Terminal 3 — React Frontend
cd frontend-react
npm run dev
```

- **Backend**: http://localhost:8000 (Swagger: http://localhost:8000/docs)
- **Frontend**: http://localhost:5175

---

## Scheduling Algorithm

```
Priority Score = 0.35 × Urgency + 0.25 × Deadline Proximity + 0.25 × Business Impact + 0.15 × Dependency Weight
```

| Factor | Weight | Calculation |
|--------|--------|-------------|
| Urgency | 35% | Critical=1.0, High=0.75, Medium=0.5, Low=0.25 |
| Deadline Proximity | 25% | Overdue=1.0, ≤24h=0.95, ≤3d=0.8, ≤1w=0.5, None=0.3 |
| Business Impact | 25% | Priority level + escalation bonus (capped 1.0) |
| Dependency Weight | 15% | Has active blocker → 0.4, No blocker → 0.8 |

**Special modes:**
- **Emergency Override** — Sets score to 0.99, pushes task to top
- **Post-Emergency Recovery** — Rebalances all priorities after crisis resolution
- **Deadline Risk Detection** — Flags tasks above configurable threshold (default 0.75)
- **Recurring Blocker Escalation** — Auto-escalates blockers appearing in 2+ meetings

---

## License

MIT
