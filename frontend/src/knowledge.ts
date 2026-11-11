export interface Topic { id: string; title: string; subtitle: string; facts: [string, string, string][] }
export const topics: Topic[] = [
  { id: 'about', title: 'About this Project', subtitle: 'A safe public-sector sandbox for Chapter 2: MCP participants and trust boundaries.', facts: [
    ['What is Civic Compass?', 'A synthetic citizen-services learning application.', 'The councils, fees, rules, cases and appointment choices are fictional.'],
    ['Which domains does it demonstrate?', 'Permits and welfare, implemented as separate agencies.', 'Four services use two bounded MCP servers; this is not a generic chatbot reskin.'],
    ['Which councils appear in the demo?', 'Havenbrook and Riverton are fictional municipality workspaces.', 'Workspace authorization is checked in the host and persisted policy, not merely hidden in the UI.'],
    ['Does passing the screening confer entitlement?', 'No. Screening is illustrative guidance, never a government decision.', 'A real authorized agency must establish applicable rules and legal eligibility.'],
    ['What does confirming a preview create?', 'Only a PostgreSQL-backed local guidance draft.', 'No application, payment, government submission or real appointment reservation happens.'],
    ['Does the workflow use an external language model?', 'No. It uses deterministic LangGraph orchestration with LangChain tools.', 'User questions are retained as notes; no model provider or external LangSmith trace upload is used.'],
    ['Is the identity picker production authentication?', 'No. It is an explicitly labelled synthetic identity selector.', 'Production requires verified identity, secure sessions and stronger authorization and operational controls.'],
  ] },
  { id: 'architecture', title: 'Architecture & Trust Boundaries', subtitle: 'Identity, municipality, agency and approval are separate boundaries.', facts: [
    ['Who is the MCP host?', 'The Python backend controls the selected agency and tool workflow.', 'The React browser calls REST routes; it does not directly instantiate the official MCP client.'],
    ['What does the MCP client do?', 'It establishes the official protocol session with one scoped agency server.', 'Trusted actor, workspace and agency context is configured by the host, not by user-supplied endpoints.'],
    ['May a permits server inspect welfare records?', 'No, even when the caller is an administrator.', 'Role authorization never removes the independent agency boundary.'],
    ['What distinguishes a workspace boundary?', 'It separates the two fictional municipalities.', 'Alex cannot access Riverton; Maya may select both, while each agency remains separately bounded.'],
    ['How are same-named agency tools distinguished?', 'The registry uses compound agency:name capability identifiers.', 'permits:application_status and welfare:application_status are distinct policy entries.'],
    ['Who owns each capability?', 'The corresponding agency team owns its tools, resource and prompt.', 'Actual SDK discovery reports the provider, owner, protocol and write/read classification.'],
    ['Can model text authorize a draft write?', 'No. A persisted independent approval is required.', 'The read-only graph cannot call save_request_draft; writes use a separate approval path.'],
  ] },
  { id: 'workflow', title: 'Workflow & Infographics', subtitle: 'Six deterministic stages, five evidence-bearing tool calls and a separate approval path.', facts: [
    ['What determines the workflow agency?', 'The selected approved service fixes permits or welfare.', 'Free text cannot change the agency or request arbitrary tool execution.'],
    ['What is the first graph stage?', 'catalogue_lookup invokes the selected agency service_catalogue tool.', 'The host verifies that the selected service exists in the returned agency catalogue.'],
    ['How many graph stages compose guidance?', 'Six: catalogue, eligibility, case, appointments, referral and composition.', 'Five stages invoke read tools; compose_guidance validates the final Pydantic contract.'],
    ['How is case status scoped?', 'The case must satisfy actor, municipality and agency checks.', 'Unknown or unauthorized cases fail explicitly. An omitted case deliberately returns no linked application.'],
    ['Are the appointment choices reservations?', 'No. They are sample choices that can be saved as draft notes.', 'There is no real booking endpoint or reservation side effect.'],
    ['What happens after a draft preview?', 'The citizen separately confirms or rejects its exact snapshot.', 'A ten-minute approval binds actor, workspace and the proposed draft contents.'],
    ['What evidence accompanies guidance?', 'Five dated, synthetic agency sources plus MCP invocation records.', 'The UI exposes method, provider, duration, outcome, pinned protocol and correlation identifiers.'],
  ] },
  { id: 'code', title: 'Explain the Code', subtitle: 'Follow the real files from typed requests to agency tools and atomic persistence.', facts: [
    ['Where are REST contracts validated?', 'models.py defines strict Pydantic inputs and outputs.', 'Undeclared fields are forbidden; profile ranges and service identifiers are bounded.'],
    ['Where is the workflow implemented?', 'navigator_agent.py contains the deterministic NavigatorAgent StateGraph.', 'A LangChain tool wrapper allows only five read capabilities and excludes draft writes.'],
    ['Where are real MCP declarations located?', 'permits_mcp.py and welfare_mcp.py each define one agency server.', 'mcp_server.py is only the trusted stdio launcher; domain rules live in domain.py.'],
    ['What protects database operations?', 'store.py uses parameterized Psycopg SQL and scoped PostgreSQL transactions.', 'Draft and audit writes commit together; uniqueness and row locks prevent duplicate drafts.'],
    ['How are SDK failures contained?', 'mcp_adapter.py applies concurrency limits, timeouts and an agency circuit breaker.', 'Transport failures are categorized explicitly; anticipated application errors are raised after SDK cleanup.'],
    ['How are internal composition instructions presented?', 'The UI explains the mechanism without exposing raw internal prompt contents.', 'LangChain Documents preserve source metadata; a bounded prompt is formatted without an external model call.'],
    ['How are frontend deep links preserved?', 'Vite proxies /api/v1 while /api remains the React documentation route.', 'A broad /api proxy would incorrectly send the API Explorer page request to the backend.'],
  ] },
  { id: 'tools', title: 'Tools & Frameworks', subtitle: 'The recommended Python, React and MCP stack, with real LangChain and LangGraph usage.', facts: [
    ['Which HTTP backend is used?', 'FastAPI and Pydantic provide typed REST routes and generated OpenAPI.', 'Swagger and the in-app explorer use the same live schema, not separately maintained mock documentation.'],
    ['Which MCP implementation is used?', 'The official mcp Python SDK uses negotiated stdio sessions.', 'Version 2.3.0 is pinned with protocol baseline 2026-07-28; MCP is not simulated with ordinary REST calls.'],
    ['What does LangChain do here?', 'It supplies the read-tool wrapper, source Documents and bounded prompt formatting.', 'There is no external model invocation; deterministic output avoids unsupported legal or entitlement claims.'],
    ['What does LangGraph do here?', 'It runs an actual six-node StateGraph in a fixed bounded order.', 'The Lite graph has no durable checkpoint or automatic crash recovery; those remain production gates.'],
    ['Which persistent database is used?', 'PostgreSQL 17 with Psycopg 3 and JSONB snapshots.', 'Separate Compose volumes isolate Chapter 2 from the running Chapter 1 application.'],
    ['Which UI tools are used?', 'React, TypeScript, React Router, Vite and Lucide icons.', 'Local CSS supplies responsive infographics and reduced-motion-aware animation without third-party asset calls.'],
    ['How is the implementation verified?', 'Pytest, Vitest and Playwright cover backend, UI and real browser journeys.', 'OpenTelemetry SDK counters, spans and latency histograms provide local runtime evidence; metrics reset on restart.'],
  ] },
  { id: 'glossary', title: 'Term glossary', subtitle: 'A left-menu reference for the terminology used throughout the project.', facts: [
    ['What is an MCP host?', 'The application that governs context, client connections and user approval.', 'Here the Python backend owns the fixed agency workflow and independent draft approval path.'],
    ['What is an MCP server?', 'A provider exposing protocol tools, resources and prompts.', 'The permits and welfare servers own distinct scopes even where their local method names match.'],
    ['What is a tool?', 'A callable capability with a declared input/output contract.', 'Five read tools build guidance; save_request_draft is a separately approval-gated write tool.'],
    ['What is a resource?', 'URI-addressed context read through the MCP resource protocol.', 'municipal://{agency}/requests/{request_id} exposes only an actor-owned request in that agency.'],
    ['What is a governed prompt?', 'A provider-owned versioned instruction template, not authorization.', 'guided_service is discovered and retrieved through MCP; it cannot bypass approval or agency checks.'],
    ['What is idempotency?', 'Reusing the same key and input returns the same completed request.', 'Changing the payload for an existing key fails; draft uniqueness separately protects repeated confirmations.'],
    ['What is provenance?', 'Evidence identifying a source, its owner, date and synthetic classification.', 'Provenance enables inspection but does not turn fictional rules into verified legal guidance.'],
  ] },
  { id: 'api', title: 'API Contracts', subtitle: 'One live OpenAPI contract, explicit errors and discoverable MCP capabilities.', facts: [
    ['Where can HTTP APIs be inspected?', 'The in-app API Explorer, /docs Swagger and /openapi.json.', 'Every route is generated from the FastAPI contracts and documented with parameters and response shapes.'],
    ['How are browser writes guarded?', 'They require the civic write header and an approved local origin.', 'The demo also uses an HttpOnly SameSite Strict identity cookie. These are not replacements for real authentication.'],
    ['Which header protects consultation retries?', 'Idempotency-Key binds a guidance request to its actor, workspace and payload.', 'History should be inspected before retrying ambiguous writes or requests.'],
    ['What does an API failure contain?', 'A categorized error, safe message, retryability flag and correlation ID.', 'Database credentials, provider traces and internal prompt contents are not returned as error details.'],
    ['Can the in-app explorer execute writes?', 'No. It offers read-only GET execution; Swagger supports explicit writes.', 'A Swagger identity selection creates the cookie, and its documented civic header enables guarded writes.'],
    ['Who may change capability policy?', 'Only the synthetic administrator, within an authorized municipality.', 'Policy changes are audited; disabling a capability is enforced in the host and agency domain.'],
    ['Are HTTP routes the MCP protocol?', 'No. HTTP serves the UI; separate official SDK sessions perform MCP calls.', 'Tools, resources and prompts are discovered through MCP methods, not inferred from the REST schema.'],
  ] },
]
const misconceptions = [
  'Any administrator may bypass every agency boundary.',
  'A saved local draft is an official government submission.',
  'A prompt automatically grants authority to write records.',
  'The React UI directly calls an unscoped government server.',
  'An illustrative screening result creates legal entitlement.',
  'Unknown cases silently fall back to another citizen record.',
  'PostgreSQL persistence is unnecessary because the UI stores everything.',
  'MCP tools are ordinary undocumented browser REST requests.',
]
export function questions(topic: Topic) {
  return topic.facts.map(([prompt, correct, explanation], index) => {
    const choices = [correct, ...[0, 1, 2].map(offset => misconceptions[(index + offset) % misconceptions.length])]
    const shift = index % choices.length
    return { id: `${topic.id}-${index}`, prompt, correct, explanation, choices: [...choices.slice(shift), ...choices.slice(0, shift)] }
  })
}
