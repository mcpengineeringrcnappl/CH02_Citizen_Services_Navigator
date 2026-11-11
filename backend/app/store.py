import hashlib
import json
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from .models import AppError

USERS = {
    "alex": {"id": "alex", "name": "Alex Morgan", "role": "citizen", "workspaces": ["north"]},
    "riley": {"id": "riley", "name": "Riley Chen", "role": "citizen", "workspaces": ["south"]},
    "jordan": {"id": "jordan", "name": "Jordan Patel", "role": "caseworker", "workspaces": ["north"]},
    "maya": {"id": "maya", "name": "Maya Wells", "role": "admin", "workspaces": ["north", "south"]},
}
WORKSPACES = {
    "north": {"id": "north", "name": "Havenbrook Council", "description": "Fictional northern municipality"},
    "south": {"id": "south", "name": "Riverton Council", "description": "Fictional southern municipality"},
}
NAMES = {"service_catalogue": "tool", "eligibility_guidance": "tool", "application_status": "tool",
         "appointment_availability": "tool", "agency_referral": "tool", "save_request_draft": "tool",
         "request_profile": "resource", "guided_service": "prompt"}
CAPABILITIES = {f"{agency}:{name}": (agency, name, kind) for agency in ("permits", "welfare") for name, kind in NAMES.items()}


def now():
    return datetime.now(timezone.utc).isoformat()


def authorize(actor, workspace):
    if actor not in USERS or workspace not in USERS[actor]["workspaces"]:
        raise AppError("permission_denied", "This identity cannot access that municipality.", 403)


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


class Store:
    def __init__(self, dsn):
        self.dsn = dsn

    @contextmanager
    def connect(self):
        with psycopg.connect(self.dsn, row_factory=dict_row, connect_timeout=5) as db:
            db.execute("SET LOCAL lock_timeout='10s'")
            yield db

    def initialize(self):
        with self.connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS requests (
                  id TEXT PRIMARY KEY, actor TEXT NOT NULL, workspace TEXT NOT NULL, status TEXT NOT NULL,
                  payload JSONB NOT NULL, result JSONB, error JSONB, payload_hash TEXT NOT NULL,
                  idempotency_key TEXT NOT NULL, created_at TEXT NOT NULL, correlation_id TEXT NOT NULL,
                  UNIQUE(actor,workspace,idempotency_key));
                CREATE TABLE IF NOT EXISTS approvals (
                  id TEXT PRIMARY KEY, request_id TEXT NOT NULL REFERENCES requests(id),
                  actor TEXT NOT NULL, workspace TEXT NOT NULL, snapshot JSONB NOT NULL,
                  snapshot_hash TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL, expires_at TEXT NOT NULL,
                  UNIQUE(request_id,snapshot_hash));
                CREATE TABLE IF NOT EXISTS drafts (
                  id TEXT PRIMARY KEY, approval_id TEXT NOT NULL UNIQUE REFERENCES approvals(id),
                  actor TEXT NOT NULL, workspace TEXT NOT NULL, snapshot JSONB NOT NULL, created_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS audit (
                  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY, actor TEXT NOT NULL, workspace TEXT NOT NULL,
                  action TEXT NOT NULL, resource TEXT NOT NULL, outcome TEXT NOT NULL, correlation_id TEXT NOT NULL, created_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS invocations (
                  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY, request_id TEXT NOT NULL, actor TEXT NOT NULL, workspace TEXT NOT NULL,
                  provider TEXT NOT NULL, method TEXT NOT NULL, duration_ms INTEGER NOT NULL,
                  outcome TEXT NOT NULL, protocol TEXT NOT NULL, correlation_id TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS feedback (
                  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY, request_id TEXT NOT NULL REFERENCES requests(id),
                  actor TEXT NOT NULL, rating TEXT NOT NULL, reason TEXT NOT NULL, created_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS capabilities (
                  workspace TEXT NOT NULL, capability TEXT NOT NULL, enabled BOOLEAN NOT NULL,
                  PRIMARY KEY(workspace,capability));
            """)
            with db.cursor() as cursor:
                cursor.executemany("INSERT INTO capabilities VALUES(%s,%s,TRUE) ON CONFLICT DO NOTHING",
                                   [(workspace, name) for workspace in WORKSPACES for name in CAPABILITIES])

    def guard(self, actor, workspace, capability=None):
        authorize(actor, workspace)
        if capability:
            with self.connect() as db:
                row = db.execute("SELECT enabled FROM capabilities WHERE workspace=%s AND capability=%s", (workspace, capability)).fetchone()
            if not row or not row["enabled"]:
                raise AppError("capability_disabled", "This agency capability is disabled by municipality policy.", 409)

    def write_audit(self, db, actor, workspace, action, resource, outcome, trace):
        db.execute("INSERT INTO audit(actor,workspace,action,resource,outcome,correlation_id,created_at) VALUES(%s,%s,%s,%s,%s,%s,%s)",
                   (actor, workspace, action, resource, outcome, trace, now()))

    def request(self, actor, workspace, request_id):
        authorize(actor, workspace)
        with self.connect() as db:
            row = db.execute("SELECT id,actor,workspace,status,payload,result,error,created_at,correlation_id FROM requests WHERE id=%s AND actor=%s AND workspace=%s",
                             (request_id, actor, workspace)).fetchone()
            if not row:
                raise AppError("not_found", "Request not found in your permitted history.", 404)
            row["invocations"] = list(db.execute("SELECT provider,method,duration_ms,outcome,protocol,correlation_id FROM invocations WHERE request_id=%s AND actor=%s AND workspace=%s ORDER BY id",
                                               (request_id, actor, workspace)))
        return row

    def create_request(self, actor, payload, key, trace):
        workspace = payload["workspace_id"]
        authorize(actor, workspace)
        digest = fingerprint(payload)
        with self.connect() as db:
            row = db.execute("SELECT id,payload_hash,status FROM requests WHERE actor=%s AND workspace=%s AND idempotency_key=%s", (actor, workspace, key)).fetchone()
            if row:
                if row["payload_hash"] != digest:
                    raise AppError("conflict", "Idempotency key is bound to different input.", 409)
                if row["status"] == "processing":
                    raise AppError("conflict", "Request is processing. Inspect history before retrying.", 409)
                return row["id"], False
            request_id = uuid.uuid4().hex
            try:
                db.execute("INSERT INTO requests(id,actor,workspace,status,payload,payload_hash,idempotency_key,created_at,correlation_id) VALUES(%s,%s,%s,'processing',%s,%s,%s,%s,%s)",
                           (request_id, actor, workspace, Jsonb(payload), digest, key, now(), trace))
            except psycopg.errors.UniqueViolation as error:
                raise AppError("conflict", "A duplicate request is processing. Inspect history.", 409) from error
        return request_id, True

    def finish(self, actor, workspace, request_id, trace, result=None, error=None):
        status = "failed" if error else "completed"
        with self.connect() as db:
            db.execute("UPDATE requests SET status=%s,result=%s,error=%s WHERE id=%s",
                       (status, Jsonb(result) if result else None, Jsonb(error) if error else None, request_id))
            self.write_audit(db, actor, workspace, "consult_service", request_id, status, trace)

    def preview(self, actor, workspace, request_id, appointment_id, trace):
        record = self.request(actor, workspace, request_id)
        if record["status"] != "completed":
            raise AppError("conflict", "Only completed guidance can be previewed.", 409)
        result = record["result"]
        self.guard(actor, workspace, f'{result["service"]["agency"]}:save_request_draft')
        slot = next((item for item in result["appointments"] if item["id"] == appointment_id), None)
        if appointment_id and slot is None:
            raise AppError("validation", "Choose an appointment from this request's returned availability.", 422)
        snapshot = {"service": result["service"], "eligibility": result["eligibility"], "referral": result["referral"],
                    "appointment": slot, "summary": result["summary"]}
        digest = fingerprint(snapshot)
        with self.connect() as db:
            db.execute("SELECT id FROM requests WHERE id=%s FOR UPDATE", (request_id,))
            previous = db.execute("SELECT * FROM approvals WHERE request_id=%s AND snapshot_hash=%s FOR UPDATE", (request_id, digest)).fetchone()
            if previous:
                saved = db.execute("SELECT id FROM drafts WHERE approval_id=%s", (previous["id"],)).fetchone()
                if saved or (previous["status"] in ("pending", "approved") and previous["expires_at"] > now()):
                    return previous
                db.execute("DELETE FROM approvals WHERE id=%s", (previous["id"],))
            approval_id = uuid.uuid4().hex
            expiry = (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat()
            db.execute("INSERT INTO approvals VALUES(%s,%s,%s,%s,%s,%s,'pending',%s,%s)",
                       (approval_id, request_id, actor, workspace, Jsonb(snapshot), digest, now(), expiry))
            self.write_audit(db, actor, workspace, "preview_guidance_draft", approval_id, "pending", trace)
            return db.execute("SELECT * FROM approvals WHERE id=%s", (approval_id,)).fetchone()

    def decide(self, actor, approval_id, decision, trace):
        with self.connect() as db:
            row = db.execute("SELECT * FROM approvals WHERE id=%s AND actor=%s FOR UPDATE", (approval_id, actor)).fetchone()
            if not row:
                raise AppError("not_found", "Approval not found for this identity.", 404)
            authorize(actor, row["workspace"])
            target = "approved" if decision == "approve" else "rejected"
            if row["status"] == target:
                return row
            if row["status"] != "pending":
                raise AppError("conflict", "This preview already has a different decision.", 409)
            if row["expires_at"] <= now():
                raise AppError("approval_expired", "The preview expired. Create a fresh preview.", 409)
            db.execute("UPDATE approvals SET status=%s WHERE id=%s", (target, approval_id))
            self.write_audit(db, actor, row["workspace"], "approval_decision", approval_id, target, trace)
            return {**row, "status": target}

    def save(self, actor, workspace, agency, approval_id, trace):
        self.guard(actor, workspace, f"{agency}:save_request_draft")
        with self.connect() as db:
            row = db.execute("SELECT * FROM approvals WHERE id=%s AND actor=%s AND workspace=%s FOR UPDATE", (approval_id, actor, workspace)).fetchone()
            if not row or row["status"] != "approved":
                raise AppError("approval_required", "An independently approved preview is required.", 403)
            if row["snapshot"]["service"]["agency"] != agency:
                raise AppError("permission_denied", "This agency cannot execute another agency's approval.", 403)
            existing = db.execute("SELECT id FROM drafts WHERE approval_id=%s", (approval_id,)).fetchone()
            if existing:
                return {"draft_id": existing["id"], "status": "saved", "duplicate_protected": True}
            if row["expires_at"] <= now():
                raise AppError("approval_expired", "Approval expired before draft execution.", 409)
            draft_id = f"draft-{uuid.uuid4().hex[:12]}"
            db.execute("INSERT INTO drafts VALUES(%s,%s,%s,%s,%s,%s)", (draft_id, approval_id, actor, workspace, Jsonb(row["snapshot"]), now()))
            self.write_audit(db, actor, workspace, "save_guidance_draft", draft_id, "saved", trace)
        return {"draft_id": draft_id, "status": "saved", "duplicate_protected": False}
