# Contributing to Self-Learning AI Agents

Thanks for your interest in contributing! This guide will help you get set up.

## Development Setup

```bash
# Clone the repo
git clone https://github.com/incidentfox/self-learning-ai-agent.git
cd self-learning-ai-agent

# Copy environment template
cp .env.example .env
# Edit .env — set at minimum OPENAI_API_KEY and ANTHROPIC_API_KEY

# Start core services
make dev

# Run E2E tests
make test-e2e
```

### Service-Specific Development

Each service has its own `CLAUDE.md` with service-specific patterns and key files:

| Service | Directory | Docs |
|---------|-----------|------|
| Config Service | `config-service/` | `config-service/CLAUDE.md` |
| Learning Engine | `learning-engine/` | `learning-engine/CLAUDE.md` |
| Agent Service | `agent-service/` | `agent-service/CLAUDE.md` |
| Slack Bot | `slack-bot/` | `slack-bot/CLAUDE.md` |
| Web UI | `web-ui/` | `web-ui/CLAUDE.md` |

## Coding Standards

- **Python**: Use `ruff` for linting. Follow existing patterns in the codebase.
- **TypeScript**: Follow existing Next.js conventions in `web-ui/`.
- **LLM calls**: Always use `litellm` in `learning-engine`. Never call providers directly.
- **Database**: Use SQLAlchemy async sessions. Migrations via Alembic.
- **Testing**: Prefer real E2E tests over mocks. Use real LLM calls when testing knowledge quality.

## Adding a New Integration Connector

The connector framework makes it easy to add new data sources:

1. Create `learning-engine/connectors/your_connector.py`
2. Implement the `BaseConnector` interface (`validate_credentials`, `fetch_all`, `fetch_since`)
3. Add the type to `IntegrationType` enum in `config-service/src/db/models.py`
4. Add it to the DB enum: `ALTER TYPE integrationtype ADD VALUE 'your_type';`
5. Register in `ConnectorManager` (`learning-engine/connectors/manager.py`)

See `learning-engine/connectors/notion.py` for a reference implementation.

## Adding a New Use Case

Use cases are defined in `config-service/src/core/use_cases.py`. Each use case specifies:

- **Persona**: How the agent responds
- **Extraction prompt**: What knowledge to extract from conversations
- **Structured extractions**: Domain-specific structured data (action items, decisions, etc.)
- **Staleness threshold**: How long before knowledge is flagged as stale
- **Integration signals**: Which integrations are relevant

## Pull Requests

- Branch from `main`
- Write a clear description of what changed and why
- Include test evidence (curl commands, screenshots, or E2E test output)
- Keep PRs focused — one feature or fix per PR

## Architecture Overview

See [CLAUDE.md](CLAUDE.md) for the full architecture documentation, conventions, and key file references.

## License

By contributing, you agree that your contributions will be licensed under the Apache License 2.0.
