# Chapter 02 - Citizen Services Navigator

**Civic Compass** implements the Chapter 2 PRD as a Python/React/PostgreSQL Docker Compose learning application. It demonstrates MCP participants and independent municipal agency trust boundaries with real MCP calls and a deterministic LangGraph workflow.

> Synthetic public-sector sandbox only. Havenbrook and Riverton are fictional councils. Screening rules, case records, fees and appointment choices are illustrative. Nothing is submitted to government, paid, or booked. Never enter real citizen or regulated information.

## Run with Docker Compose

From this directory, create private local credentials once:

```bash
python3 - <<'PY'
import os
import secrets
fd = os.open(".env", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(fd, "w") as file:
    file.write("POSTGRES_PASSWORD=" + secrets.token_urlsafe(32) + "\n")
PY
docker compose up --build -d
docker compose ps
```

The credential command intentionally refuses to overwrite an existing file. Keep the existing `.env` for subsequent starts. It is ignored by source control; do not copy credentials into documentation.

| Surface | URL |
|---|---|
| Citizen navigator | <http://localhost:5174> |
| Knowledge Base | <http://localhost:5174/knowledge/about> |
| Agency architecture | <http://localhost:5174/knowledge/architecture> |
| Explain the Code | <http://localhost:5174/knowledge/code> |
| Tools & Frameworks | <http://localhost:5174/knowledge/tools> |
| Term glossary | <http://localhost:5174/knowledge/glossary> |
| Check My Understanding | <http://localhost:5174/quiz> |
| In-app API Explorer | <http://localhost:5174/api> |
| Swagger | <http://localhost:5174/docs> or <http://localhost:8002/docs> |
| OpenAPI JSON | <http://localhost:5174/openapi.json> |
| Backend readiness | <http://localhost:8002/api/v1/health> |

The API and frontend bind only to loopback. PostgreSQL is private to the Compose network and persists in `mcp-ch02-citizen_civic-data`. Chapter 1 uses different ports, subnet and volume and is not modified.

```bash
docker compose logs --tail=80 backend
docker compose stop             # retains database and credentials
docker compose up -d            # resumes this project
```

An explicit bridge subnet avoids the shared Docker default-network-pool exhaustion observed during Chapter 1. If `10.253.45.0/24` conflicts with your environment, choose a verified unused subnet through `CIVIC_SUBNET` in `.env`. Never prune unrelated networks or volumes.

## Try the complete journey

1. Select **Alex Morgan**, or use **Explore as Alex Morgan**.
2. Choose the resident parking permit and optional `case-north-permit`.
3. Generate guidance. Inspect illustrative eligibility, documents, sample fee, case status, appointments, referral, five dated sources and six graph stages.
4. Optionally choose a sample appointment note; select **Preview local guidance draft**.
5. Inspect the exact snapshot, then separately confirm or reject it. Confirmation saves a local draft only.
6. Open **Request history** to inspect the PostgreSQL draft and atomic audit evidence.
7. Try housing support with income `36001` and household size `2` for an explicit negative illustrative screening result. It is guidance, not a legal entitlement decision.
8. Inspect sixteen actually discovered capabilities, the current request MCP resource, the live API Explorer and Swagger.
9. Explore all seven Knowledge Base menus and their seven-question assessments. The assessment link is at the bottom of the left menu.

| Identity | Role | Permitted municipality |
|---|---|---|
| Alex Morgan | Citizen | Havenbrook (`north`), own cases |
| Riley Chen | Citizen | Riverton (`south`), own cases |
| Jordan Patel | Caseworker | Havenbrook, authorized cases |
| Maya Wells | Administrator | Both councils; capability policy and runtime metrics |

The picker is **not production authentication**. Sessions are four-hour, in-memory, HttpOnly SameSite Strict cookies and are lost on backend restart. Changing identity or municipality clears unsaved declarations and notes. Staff case access does not grant access to another actor's request history.

## Actual technology stack

| Technology | Implemented role |
|---|---|
| Python 3.13, FastAPI, Pydantic | Typed requests/responses, guarded REST operations, live OpenAPI and Swagger |
| Official `mcp==2.3.0` | Real stdio client/server sessions, negotiated protocol `2026-07-28`, tools/resources/prompts |
| LangChain 1.x | Read-only tool wrapper, source Documents, bounded prompt formatting |
| LangGraph 1.x | Actual six-node, deterministic `StateGraph` |
| PostgreSQL 17, Psycopg 3 | Parameterized SQL, JSONB snapshots, row locks, idempotency and atomic draft/audit transactions |
| OpenTelemetry SDK | Local request/MCP counters, HTTP latency histogram and actual spans |
| React, TypeScript, React Router, Vite, Lucide | Accessible learning UI, deep links, live documentation and local animated infographics |
| Pytest, Vitest/Testing Library, Playwright | Domain, API/database/MCP, component and real-browser tests |
| Docker Compose | Isolated database, non-root/read-only backend, frontend and service health checks |

Exact Python dependencies are pinned in [backend/requirements.lock](backend/requirements.lock); frontend dependencies in [frontend/package-lock.json](frontend/package-lock.json).

**No external language model is invoked.** The question is retained as notes, not interpreted by an LLM. LangChain supplies genuine tools/Documents/prompt formatting, and LangGraph runs the actual orchestration. External LangSmith tracing is explicitly disabled. The provider-owned `guided_service` prompt is discovered and retrieved; a separate bounded composition template is formatted locally. Raw internal instructions are not exposed by the UI.

## Architecture and boundaries

```text
React UI -> FastAPI host -> LangGraph six-node workflow
                         -> LangChain read-only tool wrapper
                         -> official MCP client
                         -> selected agency: permits OR welfare
                         -> five validated, provenance-bearing read results

Independent write path:
preview -> exact JSONB snapshot -> actor decision -> selected agency MCP tool
        -> PostgreSQL local draft + audit in one transaction
```

- One actual agency MCP server per file: [permits_mcp.py](backend/app/permits_mcp.py), [welfare_mcp.py](backend/app/welfare_mcp.py).
- One host-agent file: [navigator_agent.py](backend/app/navigator_agent.py). Its graph excludes writes.
- Permits owns parking/home-improvement; welfare owns housing/school-meals. **Even administrators cannot make one agency inspect or execute the other's records or approvals.**
- Actor, municipality, agency, resource ownership and enabled-capability policy are checked server-side.
- Actual discovery returns twelve tools, two request-resource templates and two versioned prompts. Registry policy uses compound `agency:name` identifiers.
- Tool/resource output validation rejects malformed contracts and wrong provenance owners. Categorized failures are persisted; unsafe details are not returned.
- Eight concurrent provider contexts, five-second SDK read timeout, twenty-second bounded connection context; an agency circuit opens for fifteen seconds after three transport failures.
- Consultation keys bind actor, municipality and payload. A reused key with changed input fails. A still-processing duplicate is rejected rather than silently re-executed.
- Preview snapshots expire after ten minutes. Draft uniqueness and approval row locks make repeated/concurrent execution safe; audit failure rolls back the draft.
- HTTP writes require `X-Requested-With: civic` and an approved local Origin when supplied. This supports explicit Swagger writes without weakening role/agency checks.

See [docs/API.md](docs/API.md) for every HTTP operation and MCP capability. The in-app explorer reads the same generated schema as Swagger and offers safe GET execution.

## Verified tests

Run backend tests **inside Compose**, against unique temporary PostgreSQL schemas:

```bash
docker compose exec -T backend python -m pytest -q -p no:cacheprovider
docker compose exec -T frontend npm run build
docker compose exec -T frontend npm run lint
docker compose exec -T frontend npm test
```

Real-browser tests and screenshot generation run from the host:

```bash
cd frontend
npm ci
npx playwright install chromium   # needed only if its matching browser is absent
npm run test:e2e
```

- **27 backend tests**: all four services through real SDK/LangGraph, sixteen-capability discovery, direct agency denial, foreign records/approvals, malformed provider output, idempotency, expiry/rejection, concurrent draft saves and audit rollback.
- **13 frontend tests**: seven questions for each of seven topics, valid unique choices, grading/reset, code explanation and safe API errors.
- **Four Playwright acceptance tests**: both agencies, independent local draft, history/resource evidence, seven menus and assessments, live GET documentation, Swagger write and admin visibility.
- All twelve application deep links fit **1440px, 390px and 320px** without horizontal page overflow; reduced-motion behavior is checked.
- Backend/database restart persistence is checked on real stored requests, drafts and audit counts.

Browser journeys deliberately create synthetic demo requests and drafts in the project database. Backend tests use/drop only isolated `test_<uuid>` schemas and leave the demo data intact.

## Working screenshots

These are actual Playwright screenshots of the running Docker Compose application, not mockups.

![Citizen navigator](docs/screenshots/01-navigator.png)

| Screenshot | Evidence |
|---|---|
| [01 - Citizen navigator](docs/screenshots/01-navigator.png) | Service selection and scoped workflow infographic |
| [02 - Generated guidance](docs/screenshots/02-guidance.png) | Real MCP evidence, screening, checklist and sources |
| [03 - Independent approval](docs/screenshots/03-approval.png) | Exact draft preview and separate decision |
| [04 - History](docs/screenshots/04-history.png) | PostgreSQL draft and audit trail |
| [05 - Capabilities](docs/screenshots/05-capabilities.png) | Sixteen discovered tools/resources/prompts |
| [06 - Trust boundaries](docs/screenshots/06-trust-boundaries.png) | Separate agency architecture |
| [07 - Explain the Code](docs/screenshots/07-code-walkthrough.png) | Actual host, adapter, agency and store files |
| [08 - Check My Understanding](docs/screenshots/08-understanding.png) | Topic selection and seven-question assessment |
| [09 - API Explorer](docs/screenshots/09-api-explorer.png) | Live contract and real readiness GET |
| [10 - Swagger](docs/screenshots/10-swagger.png) | Successful documented identity write |
| [11 - Mobile](docs/screenshots/11-mobile.png) | Actual 390px responsive application |

## Lite scope and production gates

Implemented: all five citizen-service read capabilities, four sample services, strict agency isolation, approved-capability discovery, source evidence, guarded local draft approval, history, feedback, administration, learning UI and tests.

Not implemented or claimed: real citizen authentication, legally authoritative eligibility, live government integrations, submissions, payments, real bookings, external LLM inference, durable LangGraph checkpoints/job recovery, schema migration tooling, backups/retention, production encryption/secrets management or telemetry export. Metrics are in memory and reset on restart; spans are real but no external exporter is configured. Verified identity, authorization review, operational SLO/load testing and regulated-data governance are release gates, not demo guarantees.

The original Chapter 2 PRD is preserved. This folder is the Chapter 2 implementation, not a claim that later chapters are complete.
