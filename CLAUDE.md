# Self-Learning Agents Platform

## What this is

A self-learning AI agent platform. Agents learn from Slack, meetings, docs, and code — getting smarter over time without manual knowledge curation.

This is production code. Think long-term about design decisions. If you see something wrong or heading in a bad direction, raise it.

## Documentation Rules (MANDATORY)

Good documentation is critical — it's how humans AND AI coding agents understand the codebase. Follow these rules:

### Keep docs updated as you go
- **`BUILD_PLAN.md`**: Update checkboxes and status as you complete work.
- **Per-service `CLAUDE.md`**: Each service directory has its own `CLAUDE.md` with service-specific context.
- **`README.md`**: Keep the quick-start and feature list current.

### What goes where
| Doc | Audience | Content |
|-----|----------|---------|
| Root `CLAUDE.md` (this file) | All agents + humans | Architecture, conventions, patterns, deployment |
| `BUILD_PLAN.md` | All agents + humans | Phase-by-phase plan with acceptance criteria and status |
| `{service}/CLAUDE.md` | Agents working on that service | Service-specific patterns, key files, how to test |
| `README.md` | Humans (GitHub visitors, contributors) | Product description, setup guide |

## Architecture

```
Slack → slack-bot (Bolt/Socket Mode) → agent-service (LLM + RAG) → learning-engine (RAPTOR + Knowledge Graph)
Web UI → agent-service ↗                    ↕
                                     config-service (PostgreSQL + pgvector)
```

### Services

| Service | Port | Stack | Purpose |
|---------|------|-------|---------|
| config-service | 8001 | FastAPI, SQLAlchemy, Alembic | Control plane: teams, channels, tokens, knowledge CRUD, analytics |
| learning-engine | 8002 | FastAPI, RAPTOR, litellm | Self-learning core: RAG retrieval, teaching, conflict resolution, pipeline |
| agent-service | 8003 | FastAPI, litellm | Chat agent with RAG tools, SSE streaming |
| slack-bot | 3001 | Slack Bolt SDK | Slack UI: OAuth, setup modals, chat, buddy escalation |
| web-ui | 3000 | Next.js 16, pnpm, TailwindCSS | Admin console + chat interface |
| meeting-bot | 8004 | FastAPI | Recall.ai webhook receiver, transcript processing |

### Database

Single PostgreSQL instance with pgvector extension. All services connect to it via config-service API (except learning-engine which has direct DB access for vector operations).

## MVP: Single Default Team

For MVP, we run single-tenant with a default org + team seeded on startup. No multi-tenant routing, no org switcher, no team management UI. The schema supports multi-tenant (org → team → channel) but the app assumes one team.

- Config-service seeds a default org ("default") and team ("default") on startup
- All Slack installations attach to the default team
- All API calls use the default team_id
- `config-service/src/core/seed.py` handles this

We'll add real multi-tenant when we have >1 customer. The DB schema is ready — it's just the app layer that assumes single-tenant for now.

## Core Concepts

### Use-Case Parameterization (THE core abstraction)

Every LLM prompt, extraction pattern, integration signal, and staleness threshold is parameterized by the channel's use case. When a user adds the bot to a Slack channel, they select a use case:

- **helpdesk** — FAQs, resolution patterns, escalation paths. Staleness: 30 days.
- **engineering** — Full engineering co-pilot: architecture decisions, code conventions, K8s debugging, AWS troubleshooting, PR review, deployment correlation, observability. Staleness: 60 days.
- **engineering_onboarding** — Processes, contacts, tool guides, tribal knowledge. Staleness: 60 days.
- **chief_of_staff** — Strategic decisions, action items, blockers, cross-channel synthesis. Staleness: 14 days.
- **custom** — User describes their team; LLM generates prompts from description.

Use case definitions live in `config-service/src/core/use_cases.py`. They flow into:
- Knowledge extraction prompts (what to extract from conversations)
- Agent persona (how the bot responds)
- Integration signal detection (which tools to recommend)
- Maintenance thresholds (when knowledge goes stale)
- Suggested first questions (after onboarding)

### Buddy Channel Pattern

Each configured channel gets a private buddy channel. Buddies are humans the bot escalates to when uncertain (confidence < 0.3). Buddy channel receives:
- Escalation requests (rate-limited: max 5/hour, respects quiet hours)
- Daily learning digests
- Weekly learning reports
- Teaching items for review

### Self-Learning Loop

1. **Onboarding**: Bot scans channel history → extracts knowledge → builds RAPTOR tree → shows progress → suggests first questions
2. **Daily Learning**: New messages since last run → pre-filter → extract → conflict resolution → auto-approve high-confidence, queue rest
3. **Integration Sync**: Connected integrations (GitHub, Confluence, Notion, Jira, Linear) are automatically crawled daily — docs indexed, PRs/issues ingested, changes picked up
4. **Correction Learning**: Bot detects corrections in conversation threads → auto-learns or queues for review
5. **Observation-Driven Importance**: Every interaction records observations → importance scores decay over time → maintenance agent prunes stale knowledge

### Integration Auto-Ingestion

When an integration is connected, the system automatically crawls and indexes content into the knowledge base. This runs on initial connection + daily at 2 AM UTC.

| Integration | What's auto-ingested | Update frequency |
|---|---|---|
| Slack | Channel history, threads | Onboarding + daily |
| GitHub | README/docs, merged PRs (decisions/changes) | Daily |
| Confluence | Recently updated pages (CQL search) | Daily |
| Notion | Recently edited pages + block content | Daily |
| Jira | Recent issues (summary, status, assignee) | Daily |
| Linear | Recent issues via GraphQL | Daily |

The agent can also actively search these integrations in real-time via skills/scripts (not just the pre-indexed knowledge). Pipeline: `learning-engine/pipeline/integration_sync.py`, triggered by scheduler or `POST /api/v1/sync/integrations`.

## Deployment

### Local Development
```bash
make dev              # postgres + config + learning + agent
make dev-slack        # + slack-bot (needs SLACK_BOT_TOKEN + SLACK_APP_TOKEN)
make dev-web          # + web-ui on localhost:3000
```

### Production
- **Terraform** (`infra/terraform/`) provisions EC2 + ECR + security group
- **GitHub Actions** (`.github/workflows/deploy.yml`) builds AMD64 images on push to `main`
- **Nginx** (`infra/nginx/`) reverse proxy with SSL support
- **Docker Compose** (`docker-compose.prod.yml`) runs all services with ECR images

See `infra/` for full deployment scripts and `README.md` for quick-start guide.

### Secrets management
- **Local**: `.env` file (git-ignored)
- **Production**: `.env` on server + GHA secrets for CI/CD
- Never hardcode secrets. Never commit `.env`.

## Telemetry & Event Tracking

### Principles

Analytics are critical for the business. Every user-facing action must be tracked. This data answers:
- "Is the product working?" (for customers and for YC updates)
- "What features are used?" (for product decisions)
- "How much does each team cost us?" (for pricing)

### UsageEvent (application-level)

Every user-facing action records a `UsageEvent` to the database. This is **non-negotiable**.

Event types to track:
- `channel_created` — channel configured with use case
- `onboarding_started` / `onboarding_completed` — self-onboarding lifecycle
- `question_answered` / `question_low_confidence` — every question + confidence
- `escalated` / `buddy_responded` — buddy channel interactions
- `correction_received` — corrections detected and learned from
- `teaching_approved` / `teaching_rejected` — teaching review outcomes
- `knowledge_created` / `knowledge_updated` / `knowledge_deleted` — KB mutations
- `pipeline_completed` — daily/maintenance pipeline runs
- `integration_connected` / `integration_disconnected` — third-party integrations

All events include: `team_id`, `channel_id` (optional), `event_type`, `metadata` (JSONB), `created_at`.

### Service telemetry (infrastructure-level)

For production observability, add:
- **Structured logging**: All services use `structlog` with JSON output
- **Request tracing**: Propagate `X-Request-ID` across service boundaries
- **LLM cost tracking**: `learning-engine/core/llm.py` logs token usage per team per call
- **Health checks**: Every service exposes `GET /health`

### North star metrics (for YC updates)

1. Daily active channels (channels with at least one interaction)
2. Questions answered with confidence > 0.5 (product is useful)
3. Knowledge nodes created per week (bot is learning)
4. Buddy response rate (human-in-the-loop is working)
5. Correction-to-learning conversion rate (corrections lead to better answers)

## Patterns to Follow

### Two AI layers — agent SDK + litellm

This product has two distinct AI layers:

1. **Agent layer** (`agent-service`): Uses `claude-agent-sdk` (same SDK that powers Claude Code). This is the agentic AI that takes actions — it has tools, skills, subagents, and can execute multi-step workflows. It's the user-facing intelligence.

2. **Knowledge layer** (`learning-engine`): Uses `litellm` for knowledge extraction, embeddings, conflict resolution, and all self-learning pipeline LLM calls. This is the background intelligence that makes the agent smarter over time.

**Never use litellm in agent-service.** The agent runs on claude-agent-sdk with real tools.
**Never use claude-agent-sdk in learning-engine.** Knowledge work uses litellm for provider flexibility.

### Model Strategy

We use two providers for different tasks:

| Task | Model | Provider | Cost | Why |
|------|-------|----------|------|-----|
| **Completions** (analysis, chat) | `claude-sonnet-4-6` | Anthropic | $3/$15 per MTok | Best reasoning for knowledge extraction, conflict resolution |
| **Embeddings** | `text-embedding-3-small` | OpenAI | $0.02 per MTok | Best cost/quality for semantic search. 1536 dims. |

Both API keys (`OPENAI_API_KEY` + `ANTHROPIC_API_KEY`) are required in `.env`. Completion model set via `DEFAULT_MODEL`.

**Current model lineup** (as of Feb 2026):
| Model | API ID | Cost (in/out per MTok) | Best for |
|-------|--------|------------------------|----------|
| Claude Opus 4.6 | `claude-opus-4-6` | $5/$25 | Most complex reasoning, agents |
| Claude Sonnet 4.6 | `claude-sonnet-4-6` | $3/$15 | Best balance of quality + speed (our default) |
| Claude Haiku 4.5 | `claude-haiku-4-5-20251001` | $1/$5 | Fast, cheap tasks |
| GPT-4o | `gpt-4o` | $2.50/$10 | Alternative for comparison |
| GPT-4o mini | `gpt-4o-mini` | $0.15/$0.60 | Cheapest option |

**Future performance tuning**: Compare models on these axes:
- **Quality**: knowledge extraction correctness, conflict resolution accuracy, answer quality
- **Cost**: tokens per operation × price. Track via `llm.py` usage logging per team.
- **Latency**: time-to-first-token for streaming, total response time
- For embeddings: `text-embedding-3-small` vs `text-embedding-3-large` (larger = better quality, 2x cost)
- Consider tiered model usage: cheap model for low-stakes tasks (question detection, staleness checks), best model for high-stakes (conflict resolution, content analysis, chat)

### Analytics from day 1
Every user-facing action records a `UsageEvent` to the database. This is non-negotiable.

### Error format
```json
{"success": true/false, "result": ..., "error": "..."}
```

### Git workflow
- Push changes regularly. Small, focused commits.
- Main branch: `main`. Feature branches for larger work.
- Remote: `https://github.com/incidentfox/self-learning-ai-agent`

## Conventions

- Python services: uv for package management, ruff for linting
- web-ui: pnpm, Next.js 16, TailwindCSS
- Database migrations: Alembic
- Auth: Bearer tokens (team tokens from config-service)
- Logging: structlog with JSON output
- Docker: All services have Dockerfiles, `docker compose up` for local dev

## Local Development

```bash
make dev          # Starts postgres + config-service + learning-engine + agent-service
make dev-slack    # Also starts slack-bot (needs SLACK_BOT_TOKEN + SLACK_APP_TOKEN)
make dev-web      # Also starts web-ui
make test         # Runs all tests
make lint         # Runs ruff
```

Only `ANTHROPIC_API_KEY` (or `OPENAI_API_KEY`) is required in `.env`. See `.env.example`.

## Key Files

| File | Purpose |
|------|---------|
| `BUILD_PLAN.md` | Phase-by-phase build plan with acceptance criteria |
| config-service/src/db/models.py | All SQLAlchemy models (14+ tables) |
| config-service/src/core/use_cases.py | Use case definitions + prompt templates |
| config-service/src/core/hierarchical_config.py | Deep merge for org→team config inheritance |
| learning-engine/core/llm.py | litellm wrapper (single LLM abstraction) |
| learning-engine/core/types.py | KnowledgeType, ObservationType, ImportanceScore |
| learning-engine/agents/teaching.py | Teaching interface with contradiction detection |
| learning-engine/agents/observations.py | Observation types for importance scoring |
| learning-engine/intelligence/conflict_resolver.py | 5x5 conflict resolution matrix |
| learning-engine/retrieval/retriever.py | Multi-strategy RAG retrieval |
| learning-engine/pipeline/orchestrator.py | Self-learning pipeline orchestrator |
| slack-bot/app.py | Bolt app, OAuth, event routing |
| slack-bot/setup_handler.py | Use case + buddy selection modals |
| agent-service/server.py | Chat agent with RAG tools + SSE streaming |

## RAG & AI Intelligence — THE Differentiator

The RAG and agent intelligence is our main selling point. Our solution outperforms SOTA including RAPTOR and mem0 in testing. This is the secret sauce. **Treat the AI pipeline as the most important code in the system.**

- Never be satisfied with "it works" — aim for the best possible retrieval quality, answer quality, and learning quality.
- Use engineering tricks: multi-strategy retrieval, LLM reranking, confidence calibration, hierarchical context, temporal awareness.
- Every retrieval improvement is a product improvement. Measure and iterate.
- When in doubt, invest more in AI quality over feature breadth.

## Testing Philosophy

**Always prefer real end-to-end tests over smoke tests with stubs.** Use real LLM calls, real database, real pgvector. If a test needs an API key, ask for one — don't mock it.

- **Unit tests**: Pure logic only (config merging, importance score math, clustering). No mocks of external services.
- **Integration tests**: Real database, real pgvector queries. Spin up postgres in Docker.
- **E2E tests**: Real LLM calls, real embeddings, real retrieval. These are the tests that matter — they prove the product works.
- **Never mock LLM responses** in tests that validate product behavior. A test that passes with a mock but fails with a real LLM is a useless test.
- **Test against `docker compose up`** — the same environment customers will use.
- **Never claim something works without actually testing it with real integration.** "Should work" is not "works." Run the actual test with real data, real Slack, real LLM, real DB. If you can't test it right now, say so and ask for what you need.

## What NOT to do

- Don't add SRE-specific logic. This is a general-purpose platform.
- Don't call LLM providers directly. Use litellm.
- Don't skip UsageEvent recording. Analytics are critical for the business.
- Don't over-engineer. Ship fast, iterate. But don't ship broken.
- Don't hardcode secrets or commit `.env` files.
- Don't build infrastructure before the product works locally. Docker Compose first, EKS later.
- Don't forget to update docs. See "Documentation Rules" above.
