import logging
import os
import secrets
import time
import uuid
from contextlib import asynccontextmanager

import psycopg
from fastapi import Depends, FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyCookie

from .domain import CASES, SERVICES, case_access, service
from .mcp_adapter import MCPAdapter, PROTOCOL
from .models import (Agency, AppError, ApprovalOut, CapabilitiesOut, CasesOut, Consultation,
                     DecisionInput, DecisionOut, ErrorOut, FeedbackInput, HealthOut, HistoryOut,
                     LoginInput, PolicyInput, PreviewInput, RequestOut, RequestResource, ServicesOut, StatusOut,
                     User, UsersOut, WorkspacesOut)
from .navigator_agent import NavigatorAgent
from .store import CAPABILITIES, USERS, WORKSPACES, Store, authorize, now
from .telemetry import Telemetry

LOGGER = logging.getLogger("civic.api")
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
COOKIE = "civic_session"
ORIGINS = {f"http://{host}:{port}" for host in ("localhost", "127.0.0.1") for port in (5174, 8002)}


def create_app(database_url=None):
    store = Store(database_url or os.environ.get("DATABASE_URL", "postgresql://civic@localhost/civic"))
    telemetry = Telemetry()
    adapter = MCPAdapter(store, telemetry)
    navigator = NavigatorAgent(adapter)
    sessions = {}

    @asynccontextmanager
    async def lifespan(_):
        store.initialize()
        yield
        sessions.clear()
        telemetry.close()

    def write_header(x_requested_with: str = Header(default="civic", description="Required on writes. Literal value civic.")):
        return x_requested_with

    errors = {code: {"model": ErrorOut, "description": label} for code, label in {
        401: "Synthetic session required", 403: "Actor, municipality or agency boundary denied",
        404: "Record not found in this scope", 409: "Approval, policy or idempotency conflict",
        422: "Input validation failed", 502: "Provider contract or protocol mismatch", 503: "PostgreSQL or agency unavailable",
    }.items()}
    app = FastAPI(title="Civic Compass - Citizen Services Navigator", version="1.0.0", lifespan=lifespan,
                  description="Chapter 2 synthetic municipal sandbox. LangGraph host, LangChain tools and official MCP SDK. "
                              "POST /api/v1/session first; Swagger uses the HttpOnly cookie. Writes require X-Requested-With: civic. "
                              "No real eligibility decision, government submission, external LLM or appointment booking.",
                  dependencies=[Depends(write_header)], responses=errors)
    app.state.store, app.state.adapter = store, adapter

    def safe_error(error, request):
        trace = request.state.trace
        LOGGER.warning("request_error category=%s status=%s trace=%s", error.category, error.status, trace)
        return JSONResponse({"error": {"category": error.category, "message": error.message, "retryable": error.retryable, "correlation_id": trace}},
                            status_code=error.status, headers={"X-Correlation-ID": trace, "Cache-Control": "no-store"})

    @app.middleware("http")
    async def policy_and_trace(request: Request, call_next):
        request.state.trace = uuid.uuid4().hex
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            if request.headers.get("origin") is not None and request.headers["origin"] not in ORIGINS:
                return safe_error(AppError("permission_denied", "Unapproved request origin.", 403), request)
            if request.headers.get("x-requested-with") != "civic":
                return safe_error(AppError("permission_denied", "Missing same-origin application header.", 403), request)
        started = time.monotonic()
        with telemetry.tracer.start_as_current_span(f"{request.method} HTTP") as span:
            request.state.trace = f"{span.get_span_context().trace_id:032x}"
            response = await call_next(request)
            route = getattr(request.scope.get("route"), "path", "unmatched")
            attributes = {"http.request.method": request.method, "http.route": route, "http.response.status_code": response.status_code}
            span.set_attributes(attributes)
            telemetry.requests.add(1, attributes)
            telemetry.latency.record((time.monotonic() - started) * 1000, attributes)
        response.headers["X-Correlation-ID"] = request.state.trace
        response.headers["Cache-Control"] = "no-store"
        LOGGER.info("http_request method=%s status=%s trace=%s", request.method, response.status_code, request.state.trace)
        return response

    @app.exception_handler(AppError)
    async def domain_error(request, error):
        return safe_error(error, request)

    @app.exception_handler(RequestValidationError)
    async def invalid_input(request, _):
        return safe_error(AppError("validation", "Check the service, municipality, case reference and synthetic declarations.", 422), request)

    @app.exception_handler(psycopg.Error)
    async def storage_error(request, error):
        LOGGER.error("storage_failure class=%s trace=%s", type(error).__name__, request.state.trace)
        return safe_error(AppError("storage_unavailable", "PostgreSQL is unavailable. Inspect history before retrying a write.", 503, True), request)

    cookie = APIKeyCookie(name=COOKIE, auto_error=False)

    def principal(token: str | None = Depends(cookie)):
        session = sessions.get(token) if token else None
        if not session or session[1] <= time.monotonic():
            if token:
                sessions.pop(token, None)
            raise AppError("authentication_required", "Select a synthetic identity to continue.", 401)
        return session[0]

    def admin(actor):
        if USERS[actor]["role"] != "admin":
            raise AppError("permission_denied", "Agency administration requires an administrator identity.", 403)

    @app.get("/api/v1/demo-identities", response_model=UsersOut, tags=["Identity"], summary="List synthetic citizens and staff")
    async def identities():
        return {"identities": list(USERS.values()), "mode": "Synthetic identity picker, not production authentication"}

    @app.post("/api/v1/session", response_model=User, tags=["Identity"], summary="Select a demo identity and issue a cookie")
    async def login(body: LoginInput, request: Request):
        sessions.pop(request.cookies.get(COOKIE), None)
        token = secrets.token_urlsafe(32)
        sessions[token] = (body.identity, time.monotonic() + 14400)
        response = JSONResponse(USERS[body.identity])
        response.set_cookie(COOKIE, token, httponly=True, samesite="strict", max_age=14400)
        return response

    @app.get("/api/v1/session", response_model=User, tags=["Identity"], summary="Read current identity")
    async def whoami(actor=Depends(principal)):
        return USERS[actor]

    @app.delete("/api/v1/session", response_model=StatusOut, tags=["Identity"], summary="Invalidate current session")
    async def logout(request: Request):
        sessions.pop(request.cookies.get(COOKIE), None)
        response = JSONResponse({"status": "signed_out"})
        response.delete_cookie(COOKIE)
        return response

    @app.get("/api/v1/workspaces", response_model=WorkspacesOut, tags=["Municipality"], summary="List authorized fictional municipalities")
    async def workspaces(actor=Depends(principal)):
        return {"workspaces": [WORKSPACES[workspace] for workspace in USERS[actor]["workspaces"]]}

    @app.get("/api/v1/services", response_model=ServicesOut, tags=["Municipality"], summary="List approved synthetic service selection metadata")
    async def services(workspace_id: str, actor=Depends(principal)):
        authorize(actor, workspace_id)
        return {"services": SERVICES}

    @app.get("/api/v1/cases", response_model=CasesOut, tags=["Municipality"], summary="List only authorized synthetic case references")
    async def cases(workspace_id: str, actor=Depends(principal)):
        authorize(actor, workspace_id)
        permitted = [case for case in CASES if case["workspace_id"] == workspace_id and (case["owner"] == actor or USERS[actor]["role"] in ("caseworker", "admin"))]
        return {"cases": permitted}

    @app.get("/api/v1/capabilities", response_model=CapabilitiesOut, tags=["MCP"], summary="Discover enabled tools, resources and prompts from both agencies")
    async def capabilities(request: Request, workspace_id: str, actor=Depends(principal)):
        return {"capabilities": await adapter.catalogue(actor, workspace_id, request.state.trace)}

    @app.get("/api/v1/resources/{agency}", response_model=RequestResource, tags=["MCP"], summary="Read a citizen-request MCP resource within its agency boundary")
    async def resource(agency: Agency, request_id: str, workspace_id: str, request: Request, actor=Depends(principal)):
        return await adapter.resource(actor, workspace_id, agency, request_id, request.state.trace)

    @app.post("/api/v1/requests", response_model=RequestOut, tags=["Guidance"], summary="Run a bounded LangGraph citizen-service workflow",
              description="Five read-only MCP tools through a LangChain tool wrapper and a versioned prompt. "
                          "The selected service fixes the agency; user text never grants tool authority. No external LLM. Requires an Idempotency-Key.")
    async def consult(body: Consultation, request: Request, idempotency_key: str = Header(min_length=8, max_length=100), actor=Depends(principal)):
        if body.case_ref:
            case = next((case for case in CASES if case["ref"] == body.case_ref), None)
            if not case:
                raise AppError("not_found", "Synthetic case reference not found.", 404)
            case_access(actor, body.workspace_id, case)
            if case["agency"] != service(body.service_id)["agency"]:
                raise AppError("permission_denied", "Selected service and case belong to different agencies.", 403)
        request_id, fresh = store.create_request(actor, body.model_dump(mode="json"), idempotency_key, request.state.trace)
        if fresh:
            try:
                result = await navigator.run(actor, body, request_id, request.state.trace)
                store.finish(actor, body.workspace_id, request_id, request.state.trace, result=result.model_dump(mode="json"))
            except AppError as error:
                store.finish(actor, body.workspace_id, request_id, request.state.trace,
                             error={"category": error.category, "message": error.message, "retryable": error.retryable})
                raise
        return store.request(actor, body.workspace_id, request_id)

    @app.get("/api/v1/requests/{request_id}", response_model=RequestOut, tags=["Guidance"], summary="Read request and MCP invocation evidence")
    async def request_detail(request_id: str, workspace_id: str, actor=Depends(principal)):
        return store.request(actor, workspace_id, request_id)

    @app.get("/api/v1/history", response_model=HistoryOut, tags=["History"], summary="Read the latest 50 actor-scoped requests, drafts and audit entries")
    async def history(workspace_id: str, actor=Depends(principal)):
        authorize(actor, workspace_id)
        with store.connect() as db:
            requests = list(db.execute("SELECT id,status,created_at,correlation_id FROM requests WHERE actor=%s AND workspace=%s ORDER BY created_at DESC LIMIT 50", (actor, workspace_id)))
            drafts = list(db.execute("SELECT id,approval_id,created_at FROM drafts WHERE actor=%s AND workspace=%s ORDER BY created_at DESC LIMIT 50", (actor, workspace_id)))
            audit = list(db.execute("SELECT action,resource,outcome,created_at,correlation_id FROM audit WHERE actor=%s AND workspace=%s ORDER BY id DESC LIMIT 50", (actor, workspace_id)))
        return {"requests": requests, "drafts": drafts, "audit": audit}

    @app.post("/api/v1/requests/{request_id}/preview", response_model=ApprovalOut, tags=["Approval"], summary="Preview an exact local guidance draft; never books or submits")
    async def preview(request_id: str, body: PreviewInput, request: Request, actor=Depends(principal)):
        row = store.preview(actor, body.workspace_id, request_id, body.appointment_id, request.state.trace)
        row.pop("snapshot_hash")
        return {**row, "explanation": "Save a local guidance draft only. No application is submitted and no appointment is booked."}

    @app.post("/api/v1/approvals/{approval_id}/decision", response_model=DecisionOut, tags=["Approval"], summary="Confirm or reject the independent draft preview",
              description="Actor/workspace/snapshot-bound, ten-minute approval. Draft and audit commit atomically; repeated confirmations return the same draft.")
    async def decision(approval_id: str, body: DecisionInput, request: Request, actor=Depends(principal)):
        row = store.decide(actor, approval_id, body.decision, request.state.trace)
        if body.decision == "reject":
            return {"status": "rejected"}
        return await adapter.save(actor, row["workspace"], row["snapshot"]["service"]["agency"], row["request_id"], approval_id, request.state.trace)

    @app.post("/api/v1/requests/{request_id}/feedback", response_model=StatusOut, tags=["Feedback"], summary="Rate guidance or flag incorrect/unsafe output")
    async def feedback(request_id: str, body: FeedbackInput, actor=Depends(principal)):
        store.request(actor, body.workspace_id, request_id)
        if body.rating != "helpful" and not body.reason.strip():
            raise AppError("validation", "Flagged guidance requires a reason.", 422)
        with store.connect() as db:
            db.execute("INSERT INTO feedback(request_id,actor,rating,reason,created_at) VALUES(%s,%s,%s,%s,%s)", (request_id, actor, body.rating, body.reason, now()))
        return {"status": "recorded"}

    @app.get("/api/v1/admin/capabilities", response_model=CapabilitiesOut, tags=["Administration"], summary="Discover all agency capabilities including disabled entries")
    async def admin_capabilities(request: Request, workspace_id: str, actor=Depends(principal)):
        admin(actor)
        return {"capabilities": await adapter.catalogue(actor, workspace_id, request.state.trace, True)}

    @app.patch("/api/v1/admin/capabilities/{capability_id}", response_model=StatusOut, tags=["Administration"], summary="Change a municipality's agency-capability policy")
    async def policy(capability_id: str, body: PolicyInput, request: Request, actor=Depends(principal)):
        admin(actor)
        authorize(actor, body.workspace_id)
        if capability_id not in CAPABILITIES:
            raise AppError("not_found", "Agency capability is not registered.", 404)
        with store.connect() as db:
            db.execute("UPDATE capabilities SET enabled=%s WHERE workspace=%s AND capability=%s", (body.enabled, body.workspace_id, capability_id))
            store.write_audit(db, actor, body.workspace_id, "capability_policy", capability_id, "enabled" if body.enabled else "disabled", request.state.trace)
        return {"status": "updated"}

    @app.get("/api/v1/health", response_model=HealthOut, tags=["Operations"], summary="Check PostgreSQL readiness and pinned framework/protocol metadata")
    async def health():
        with store.connect() as db:
            db.execute("SELECT 1")
        return {"status": "ready", "database_engine": "PostgreSQL", "protocol_version": PROTOCOL, "mcp_sdk": "2.3.0",
                "providers": ["permits", "welfare"], "orchestration": "LangGraph + LangChain tools", "mode": "synthetic-local-demo"}

    @app.get("/api/v1/telemetry", response_model=dict, tags=["Operations"], summary="Read administrator-only OpenTelemetry runtime metrics")
    async def metrics(actor=Depends(principal)):
        admin(actor)
        return telemetry.snapshot()

    return app


app = create_app()
