# Self-Learning Agents Platform — Build Plan

## Overview

Self-learning AI agent platform. Slack bot that learns from team conversations, answers questions, and gets smarter over time.

---

## User Flow (the product)

1. Customer installs Slack app (OAuth)
2. Adds bot to a channel (e.g. #support)
3. **Setup modal** pops up:
   - Step 1: Select use case (helpdesk / engineering / engineering_onboarding / custom)
   - Step 2: Select 3-5 buddies (humans for escalation + review)
4. Bot creates a private **buddy channel** (#sla-buddies-support)
5. Bot **scans channel history** → extracts knowledge → builds RAPTOR tree
6. Bot posts: "I've finished learning! Found 23 topics. Try asking me: ..."
7. **Steady state**: Bot answers @mentions and detected questions using RAG
8. **Daily learning**: New messages → extract → conflict check → auto-approve or queue
9. **Corrections**: User says "actually no, we use X" → bot detects and learns
10. **Buddy escalation**: Confidence < 0.3 → posts to buddy channel → buddy responds → bot learns
11. **Weekly report**: Monday digest to buddy channel with stats + gaps

---

## Architecture

```
Slack → slack-bot (Bolt) → agent-service (LLM + SSE) → learning-engine (RAPTOR + Knowledge Graph)
Web UI → agent-service ↗              ↕
                                config-service (PostgreSQL + pgvector)
```

| Service | Port | Purpose |
|---------|------|---------|
| config-service | 8001 | Control plane: teams, channels, tokens, knowledge CRUD, analytics |
| learning-engine | 8002 | THE PRODUCT: RAG retrieval, teaching, conflict resolution, pipeline |
| agent-service | 8003 | Chat agent with RAG tools, SSE streaming |
| slack-bot | 3001 | Slack UI: OAuth, setup modals, chat, buddy escalation |
| web-ui | 3000 | Admin console + chat interface |
| meeting-bot | 8004 | Recall.ai transcript processing |

---

## Design Refinements (R1-R10)

### R1: Onboarding Progress Visibility
After setup modal, bot posts a live-updating message (via `chat.update`):
```
Learning from this channel... (scanning 847 messages)
├── Extracted 23 topics ✓
├── Building knowledge tree... ⏳
└── Detecting integrations...
```

### R2: First Interaction Moment
After onboarding, bot posts suggested questions generated from actual extracted knowledge:
> I've finished learning! I found **23 topics** across **5 categories**.
> Try asking me:
> • "What's our refund policy?"
> • "How do we handle escalations?"

### R3: Buddy Channel Noise Control
- Confidence threshold: 0.3 (configurable per channel)
- Rate limit: Max 5 escalations/hour, then queue
- Quiet hours: Respect timezone
- Batch mode: Optional daily digest instead of real-time

### R4: In-Channel Correction Learning
- Detect corrections via LLM classification
- High confidence → auto-learn + confirm in thread
- Low confidence → queue for buddy review

### R5: Buddy Selection Guard
- Recommend 3-5. Warn if >10.

### R6: Post-Setup Reconfiguration
- `/sla-settings` slash command reopens setup modal with current values

### R7: Steady-State Behavior
- @mentions: always respond
- DMs: always respond
- Channel messages: LLM classifies if it's a question (use case parameterized)
- Never respond to casual chat

### R8: Weekly Learning Report
Every Monday to buddy channel: questions answered, topics learned, corrections, gaps.

### R9: Custom Use Case
"Custom" → user describes team → LLM generates prompts → stored in channel config.

### R10: Multi-Channel Shared Knowledge
Knowledge is team-scoped. Bot adjusts persona per channel's use case.

---

## Phase 1: Foundation ✅ PARTIALLY DONE

### What exists
- [x] Repo structure (6 services, all directories)
- [x] CLAUDE.md, .env.example, .gitignore
- [x] docker-compose.yml, Makefile
- [x] Config-service: models.py (14+ tables with proper indexes), settings.py, database.py
- [x] Config-service: hierarchical_config.py (deep merge for org→team config inheritance)
- [x] Config-service: use_cases.py (helpdesk/engineering/onboarding/custom with full prompts)
- [x] Config-service: auth middleware (bearer token + internal header)
- [x] Config-service: 7 route files (config, channels, tokens, knowledge, teaching, analytics, installations)
- [x] Config-service: Dockerfile, alembic.ini, alembic/env.py
- [x] Learning-engine: core/llm.py (litellm wrapper with completion, embed, JSON parse)
- [x] Learning-engine: core/types.py (KnowledgeType, ObservationType, ImportanceScore with decay)
- [x] Slack-bot: app.py (Bolt with OAuth, Socket Mode + HTTP, App Home)
- [x] Slack-bot: setup_handler.py (2-step modal: use case + buddy selection + buddy channel creation)
- [x] Slack-bot: chat_handler.py (basic @mention + DM handling)
- [x] Slack-bot: config_client.py, installation_store.py
- [x] Agent-service: server.py with SSE streaming stub
- [x] Meeting-bot: server.py stub
- [x] Web-ui: Next.js hello world

### What's missing from Phase 1
- [ ] **Alembic initial migration** — `alembic revision --autogenerate -m "initial"` never run
- [ ] **Docker compose verified working** — build started but never confirmed
- [ ] **Config-service route error handling** — routes work but missing edge cases
- [ ] **Request ID middleware** — no X-Request-ID propagation yet

### Phase 1 acceptance criteria
- `make dev` starts postgres + config-service + learning-engine
- `make dev-slack` adds slack-bot (needs SLACK_BOT_TOKEN + SLACK_APP_TOKEN)
- Bot installs via OAuth → setup modal → buddy channel created → UsageEvent in DB

---

## Phase 2: Self-Learning Core ❌ NOT STARTED

**This is THE product.** The learning-engine server.py is all `# TODO` stubs. ~30 files need to be created.

### 2.1 RAPTOR Library → `learning-engine/raptor_lib/`

RAPTOR library implementation (~5,400 LOC)

| File | Source | Lines | Purpose |
|----------------|-----------|-------|---------|
| `tree_structures.py` | `raptor_lib/tree_structures.py` | 45 | Node/Tree dataclasses |
| `cluster_utils.py` | `raptor_lib/cluster_utils.py` | 380 | UMAP + GMM clustering |
| `tree_builder.py` | `raptor_lib/tree_builder.py` | 574 | Build RAPTOR tree from chunks |
| `tree_retriever.py` | `raptor_lib/tree_retriever.py` | 331 | Retrieve from tree via path scoring |
| `tree_merge.py` | `raptor_lib/tree_merge.py` | 312 | Merge new knowledge into existing tree |
| `incremental.py` | `raptor_lib/incremental.py` | 666 | Incremental tree updates |
| `embedding_cache.py` | `raptor_lib/embedding_cache.py` | 159 | Cache embeddings to reduce API costs |
| `summarization.py` | `raptor_lib/SummarizationModels.py` | 673 | LLM summarization via llm.py |

**Porting changes:**
- Use `core/llm.py` instead of direct OpenAI/Anthropic calls
- Store nodes in `knowledge_nodes` table (pgvector) instead of in-memory pickle
- Reconstruct trees via parent_id references

### 2.2 Knowledge Graph → `learning-engine/core/`

Knowledge graph implementation (~1,500 LOC)

| File | Source | Lines | Purpose |
|----------------|-----------|-------|---------|
| `graph.py` | `graph/graph.py` | 698 | Entity/relationship graph with NetworkX |
| `entities.py` | `graph/entities.py` | 527 | Entity types (generalized from SRE) |
| `node.py` | `core/node.py` | 584 | KnowledgeNode in-memory representation |
| `metadata.py` | `core/metadata.py` | 310 | Node metadata (source, confidence, lineage) |

**Porting changes:**
- Generalize entity types from SRE (services, runbooks) to generic (topics, processes, contacts, tools)
- Store graph in `knowledge_edges` table

### 2.3 Teaching & Conflict Resolution → `learning-engine/agents/` + `learning-engine/intelligence/`

Teaching & conflict resolution (~4,000 LOC)

| File | Source | Lines | Purpose |
|----------------|-----------|-------|---------|
| `agents/teaching.py` | `agents/teaching.py` | 780 | Teaching pipeline: dedupe, merge, validate |
| `agents/observations.py` | `agents/observations.py` | 517 | Observation recording + importance updates |
| `agents/maintenance.py` | `agents/maintenance.py` | 808 | Staleness detection, gap analysis, contradiction finding |
| `intelligence/conflict_resolver.py` | `intelligence/conflict_resolver.py` | 575 | 5×5 conflict matrix (skip/merge/replace/flag) |
| `intelligence/analyzer.py` | `intelligence/analyzer.py` | 567 | Content analysis for teaching validation |
| `intelligence/models.py` | `intelligence/models.py` | 313 | Result dataclasses |
| `intelligence/prompts.py` | `intelligence/prompts.py` | 478 | **REWRITE** — use-case-parameterized prompts |

**Important:** ALL LLM prompts accept use_case context from `use_cases.py`. Every prompt is parameterized by use case.

### 2.4 Retrieval System → `learning-engine/retrieval/`

Multi-strategy retrieval system (~2,800 LOC)

| File | Source | Lines | Purpose |
|----------------|-----------|-------|---------|
| `retriever.py` | `retrieval/retriever.py` | 553 | Unified multi-strategy retriever |
| `strategies.py` | `retrieval/strategies.py` | 1817 | Tree path + graph + semantic search |
| `reranker.py` | `retrieval/reranker.py` | 498 | LLM-based reranking |

**Porting changes:**
- Replace FAISS with pgvector for vector search
- Add use-case-aware ranking boost
- Remove INCIDENT retrieval mode

### 2.5 Pipeline → `learning-engine/pipeline/`

Pipeline orchestration (~3,500 LOC)

| File | Source | Lines | Purpose |
|----------------|-----------|-------|---------|
| `orchestrator.py` | `pipeline.py` | 205 | Pipeline coordinator |
| `onboarding.py` | `tasks/onboarding_scan.py` | 873 | Self-onboarding: scan channel history |
| `daily_learning.py` | `tasks/ingestion.py` | 549 | Daily: new messages → extract → teach |
| `maintenance.py` | `tasks/maintenance.py` | 260 | Staleness, gaps, contradictions |
| `scanners/base.py` | — | new | Scanner base class |
| `scanners/slack_scanner.py` | `tasks/scanners/slack_scanner.py` | 538 | Slack channel scanner |

**Porting changes:**
- Generalize from SRE incident channels to any channel
- Use-case-parameterized extraction prompts
- Pre-filter: skip bots, <10 char messages, reactions, joins/leaves
- Slack rate limit handling: exponential backoff, max 90 days or 10K messages

### 2.6 Update server.py

Replace ALL `# TODO` stubs with real implementations calling the ported code.

### Phase 2 acceptance criteria
- Ingest text → RAPTOR tree built → query returns relevant results with confidence
- Teaching: submit → pending → approve/reject → knowledge updated
- Conflict resolution: contradictory info → detected → resolution proposed
- Pipeline: onboarding scan → extracts knowledge → progress trackable
- Correction detection: given conversation context, identifies corrections
- Observations persist to DB, importance scores recalculate

---

## Phase 3: Slack Bot Intelligence ❌ NOT STARTED

### 3.1 Message Handling (R7)
- @mentions: always respond
- DMs: always respond
- Channel messages: LLM classifies if question (use question_detection_prompt from use_cases.py)
- Stream response via SSE → Slack `chat.update`
- Record UsageEvent + Observation on every interaction

### 3.2 Self-Onboarding (R1, R2)
- Triggered by setup modal completion
- Live-updating progress message
- Fetch channel history with pagination + rate limit backoff + pre-filter
- Run onboarding pipeline → update progress → post summary + suggested questions
- Post to buddy channel: "Onboarding complete. Review: [link]"

### 3.3 Daily Learning
- Cron/scheduled (default 2am in team timezone)
- Fetch new messages since last_scan_cursor
- Pre-filter → extract → conflict check → auto-approve high-confidence, queue rest
- Daily digest to buddy channel

### 3.4 Buddy Escalation (R3)
- Confidence < threshold → post to buddy channel
- Rate limit + quiet hours + batch mode
- Buddy responds → bot learns → posts answer in original channel

### 3.5 Correction Detection (R4)
- Monitor thread after bot responds
- LLM classifies: correction?
- Auto-learn or queue → confirm to user

### 3.6 Weekly Report (R8)
Monday digest: questions answered, topics learned, corrections, gaps.

### Files to create/update
```
slack-bot/stream_handler.py     — SSE stream consumer
slack-bot/message_builder.py    — Rich Block Kit messages
slack-bot/chat_handler.py       — UPDATE: Add streaming, correction detection, escalation
slack-bot/setup_handler.py      — UPDATE: Add onboarding progress updates
slack-bot/app.py                — UPDATE: Add real App Home, settings command
slack-bot/config_client.py      — UPDATE: Richer config-service client
```


### Phase 3 acceptance criteria
- Bot responds to @mentions with RAG-augmented answers
- Bot ignores non-questions in channels
- Self-onboarding shows live progress → summary + suggested questions
- Daily learning runs → digest to buddy channel
- Buddy escalation works with rate limits
- Corrections detected and learned
- Weekly report with accurate stats

---

## Phase 3.5: Public API ✅ BUILT

Agent-service is now the single public API surface for external integrations.

### What was built
- [x] Bearer token auth on agent-service (validates against team_tokens table)
- [x] Scope-based permissions (agent:invoke, knowledge:read, knowledge:write)
- [x] Agent Runs API: POST /runs (sync + streaming), GET /runs, GET /runs/{id}, POST /runs/{id}/cancel
- [x] AgentRun DB model with full lifecycle tracking (queued → running → completed/failed/cancelled)
- [x] Three run modes: fast (~2s, direct RAG), agent (~30-60s, claude-agent-sdk), auto (heuristic)
- [x] Knowledge proxy endpoints: query, search, teach, ingest, stats
- [x] OpenAPI docs at /docs and /redoc (FastAPI auto-generated)
- [x] X-Team-ID header for internal service-to-service calls (backward compatible)

### What's not yet built (future iterations)
- [ ] Rate limiting middleware
- [ ] Webhook callbacks (notify URL when run completes)
- [ ] API versioning beyond v1
- [ ] SDK clients (Python, TypeScript, Go)
- [ ] Usage/billing tracking per API key

---

## Phase 4: Web UI ✅ MVP BUILT

### What was built
- [x] TailwindCSS v4 + PostCSS setup, dark mode, Geist fonts
- [x] Root layout with ThemeProvider, SignInGate (token auth), Sidebar
- [x] Dashboard page (`/`) — stats cards, activity feed, system status, quick actions
- [x] Chat page (`/chat`) — SSE streaming via `useAgentStream` hook, use case selector, suggested questions, markdown rendering
- [x] Knowledge base (`/knowledge`) — search, type filter, detail panel, confidence indicators
- [x] Teaching queue (`/knowledge/pending`) — approve/reject pending items, conflict display, expandable details
- [x] Analytics (`/analytics`) — north star metrics (questions, knowledge, confidence, corrections, escalations), event breakdown, teaching stats
- [x] Settings (`/settings`) — channel configs, API tokens, general settings (thresholds, schedule)
- [x] API routes: `/api/identity`, `/api/chat/stream` (SSE proxy), `/api/session/login`, `/api/session/logout`
- [x] Production Dockerfile with multi-stage build (standalone output)
- [x] SSE streaming hook, BFF proxy pattern, theme system, sidebar navigation

### What's not yet built (future iterations)
- [x] RAPTOR tree visualization (ReactFlow interactive tree graph)
- [ ] Sign in with Slack OAuth (currently token-only auth)
- [x] Integrations page (connected services management) — DONE
- [ ] Settings save functionality (currently read-only display)
- [ ] Token generation UI
- [ ] Real-time activity feed (WebSocket or polling)

---

## Phase 5: Meeting Bot ❌ NOT STARTED

- Recall.ai webhook → transcript → knowledge extraction → teaching items
- Summary to buddy channel with approve/reject buttons

---

## Phase 6: Ingestion Layer 🔄 IN PROGRESS

**Design doc**: `INGESTION_DESIGN.md`

Three ingestion patterns: Pull (crawling), Push (webhooks), On-demand (agent skills).

### Phase 6.1: Harden Existing Connectors ✅ DONE
- [x] Retry with exponential backoff on all API calls
- [x] Credential validation before crawling (detect expired/invalid/missing)
- [x] Full Notion pagination (all pages, not first 30)
- [x] `last_synced_at` cursor tracking for true incremental sync
- [x] Typed errors (`CredentialExpiredError`, `RateLimitError`, etc.)
- [x] Integration status updates on error (status=error + error_message in DB)

### Phase 6.2: Connector Abstraction ✅ DONE
- [x] `BaseConnector` interface (validate, fetch_all, fetch_since)
- [x] `ConnectorDocument` normalized document model
- [x] Extract Notion into `connectors/notion.py`
- [x] Extract GitHub into `connectors/github.py`
- [x] Extract Confluence into `connectors/confluence.py`
- [x] Extract Jira into `connectors/jira.py`
- [x] Extract Linear into `connectors/linear.py`
- [x] `ConnectorManager` orchestrator
- [ ] Alembic migration for new Integration columns

### Phase 6.3: Webhook Receiver ✅ DONE
- [x] Circleback webhook endpoint (meeting notes, action items, transcript)
- [x] GitHub webhook endpoint (PR merged, issue closed events)
- [x] `POST /api/v1/sync/{integration_type}` single integration sync
- [x] `POST /api/v1/integrations/validate` credential validation endpoint

### Phase 6.4: Integration Management ✅ DONE
- [x] Integration CRUD API in config-service (`/api/v1/integrations`)
- [x] Create, list, get, update, delete, reconnect endpoints
- [x] Credential redaction in API responses
- [x] Web UI integrations page (`/integrations`) with connect/disconnect flow
- [x] Per-integration setup instructions (Notion sharing guide, etc.)
- [x] Credential validation before saving (calls learning-engine validate endpoint)
- [x] Sync status display (last synced, errors, frequency)
- [x] Manual sync trigger button per integration
- [x] Next.js API route proxy (`/api/v1/integrations`)
- [x] Sidebar navigation entry (Plug icon)

### Phase 6.5: OAuth Flows ✅ DONE (Notion + GitHub)
- [x] OAuth routes in config-service (start + callback per provider)
- [x] Notion OAuth (public integration, consent redirect, token exchange)
- [x] GitHub OAuth (authorization code, token exchange, user info)
- [x] CSRF protection with state parameter
- [x] Web UI 1-click "Connect with..." buttons (with manual token fallback)
- [x] OAuth callback proxy routes in Next.js
- [x] Provider detection endpoint (`GET /api/v1/oauth/providers`)
- [x] Success/error redirect with banner display
- [x] `.env.example` updated with OAuth vars
- [ ] Google Drive OAuth (domain-wide delegation) — future

---

## Test Strategy

### Unit tests (per service)
- Config-service: test deep_merge, use_case lookup, auth middleware, route handlers
- Learning-engine: test RAPTOR build/query, conflict resolution, importance scoring, correction detection
- Agent-service: test RAG response generation
- Slack-bot: test setup flow, question detection, correction detection

### Integration tests
- Config-service + postgres: CRUD operations, migrations
- Learning-engine + pgvector: embed → store → retrieve
- Agent-service + learning-engine: query → RAG response

### E2E tests
- Full onboarding: install → setup → scan → query → answer
- Teaching flow: submit → review → approve → knowledge updated → better answer
- Correction flow: bot answers → user corrects → bot learns → better answer next time

