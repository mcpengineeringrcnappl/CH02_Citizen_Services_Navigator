import asyncio
import json
import logging
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path

from mcp import Client
from mcp.client.stdio import StdioServerParameters
from mcp.shared.exceptions import MCPError
from pydantic import ValidationError

from .models import (AppError, AppointmentsPart, CataloguePart, DecisionOut, EligibilityPart,
                     ProviderError, ReferralPart, RequestResource, StatusPart)
from .store import CAPABILITIES, Store

PROTOCOL = "2026-07-28"
LOGGER = logging.getLogger("civic.mcp")
OUTPUTS = {"service_catalogue": CataloguePart, "eligibility_guidance": EligibilityPart,
           "application_status": StatusPart, "appointment_availability": AppointmentsPart,
           "agency_referral": ReferralPart, "save_request_draft": DecisionOut}


class MCPAdapter:
    def __init__(self, store: Store, telemetry=None):
        self.store, self.telemetry = store, telemetry
        self.slots = asyncio.Semaphore(8)
        self.failures = {}

    @asynccontextmanager
    async def connect(self, actor, workspace, agency, trace):
        self.store.guard(actor, workspace)
        if agency not in ("permits", "welfare"):
            raise AppError("permission_denied", "Agency is not registered.", 403)
        count, when = self.failures.get(agency, (0, 0))
        if count >= 3 and time.monotonic() - when < 15:
            raise AppError("dependency_unavailable", "Agency circuit is temporarily open. Inspect history and retry after 15 seconds.", 503, True)
        params = StdioServerParameters(
            command=sys.executable, cwd=Path(__file__).resolve().parent.parent,
            args=["-m", "app.mcp_server", "--agency", agency, "--actor", actor, "--workspace", workspace, "--trace", trace],
            env={"DATABASE_URL": self.store.dsn, "PYTHONUNBUFFERED": "1", "PYTHONDONTWRITEBYTECODE": "1",
                 "LANGSMITH_TRACING": "false", "LANGCHAIN_TRACING_V2": "false"},
        )
        try:
            async with self.slots, asyncio.timeout(20):
                async with Client(params, read_timeout_seconds=5) as client:
                    pending = None
                    try:
                        if client.protocol_version != PROTOCOL:
                            raise AppError("protocol_mismatch", "Agency does not support the pinned MCP baseline.", 502)
                        yield client
                    except AppError as error:
                        pending = error
                if pending:
                    raise pending
            self.failures[agency] = (0, 0)
        except* (TimeoutError, OSError, MCPError) as error:
            self.failures[agency] = (count + 1, time.monotonic())
            LOGGER.warning("agency_unavailable agency=%s trace=%s", agency, trace)
            raise AppError("dependency_unavailable", "The agency could not complete the request. Inspect history before retrying a write.", 503, True) from error

    async def invoke(self, client, actor, workspace, agency, request_id, name, arguments, trace):
        self.store.guard(actor, workspace, f"{agency}:{name}")
        started, outcome = time.monotonic(), "failed"
        try:
            if self.telemetry:
                with self.telemetry.tracer.start_as_current_span(f"mcp.{agency}.{name}"):
                    result = await client.call_tool(name, arguments)
                self.telemetry.tools.add(1, {"mcp.provider": agency, "mcp.tool": name})
            else:
                result = await client.call_tool(name, arguments)
            if result.is_error:
                text = "\n".join(item.text for item in result.content if item.type == "text")
                text = text.removeprefix(f"Error executing tool {name}: ")
                try:
                    error = ProviderError.model_validate_json(text)
                except (ValidationError, json.JSONDecodeError) as invalid:
                    raise AppError("provider_contract", "Agency returned an invalid tool error contract.", 502) from invalid
                if error.category not in {"permission_denied", "not_found", "validation", "capability_disabled", "approval_required", "approval_expired", "conflict"}:
                    raise AppError("provider_contract", "Agency returned an unsupported error category.", 502)
                raise AppError(error.category, error.message, error.status, error.retryable)
            if not isinstance(result.structured_content, dict):
                raise AppError("provider_contract", "Agency returned invalid structured output.", 502)
            try:
                value = OUTPUTS[name].model_validate(result.structured_content).model_dump(mode="json")
            except ValidationError as error:
                raise AppError("provider_contract", "Agency tool output did not match its declared contract.", 502) from error
            if "source" in value and value["source"]["provider"] != agency:
                raise AppError("provider_contract", "Agency source owner does not match the scoped provider.", 502)
            outcome = "completed"
            return value
        finally:
            duration = round((time.monotonic() - started) * 1000)
            with self.store.connect() as db:
                db.execute("INSERT INTO invocations(request_id,actor,workspace,provider,method,duration_ms,outcome,protocol,correlation_id) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                           (request_id, actor, workspace, agency, name, duration, outcome, PROTOCOL, trace))
            LOGGER.info("tool_call provider=%s method=%s outcome=%s ms=%s trace=%s", agency, name, outcome, duration, trace)

    async def catalogue(self, actor, workspace, trace, include_disabled=False):
        async def discover(agency):
            async with self.connect(actor, workspace, agency, trace) as client:
                tools = (await client.list_tools()).tools
                templates = (await client.list_resource_templates()).resource_templates
                prompts = (await client.list_prompts()).prompts
                descriptors = [{"name": t.name, "kind": "tool", "description": t.description or "", "input_schema": t.input_schema, "uri": None} for t in tools]
                descriptors += [{"name": r.name, "kind": "resource", "description": r.description or "", "input_schema": {}, "uri": str(r.uri_template)} for r in templates]
                descriptors += [{"name": p.name, "kind": "prompt", "description": p.description or "", "input_schema": {a.name: "string" for a in p.arguments or []}, "uri": None} for p in prompts]
                result = []
                with self.store.connect() as db:
                    enabled = {r["capability"]: r["enabled"] for r in db.execute("SELECT capability,enabled FROM capabilities WHERE workspace=%s", (workspace,))}
                for item in descriptors:
                    key = f'{agency}:{item["name"]}'
                    if key not in CAPABILITIES:
                        raise AppError("provider_contract", "Unregistered agency capability.", 502)
                    if enabled[key] or include_disabled:
                        result.append({**item, "id": key, "provider": agency, "enabled": enabled[key], "approved": True,
                                       "side_effect": item["name"] == "save_request_draft", "owner": f"{agency.title()} agency team", "protocol_version": client.protocol_version})
                return result
        groups = await asyncio.gather(*(discover(agency) for agency in ("permits", "welfare")))
        return [item for group in groups for item in group]

    async def save(self, actor, workspace, agency, request_id, approval_id, trace):
        async with self.connect(actor, workspace, agency, trace) as client:
            return await self.invoke(client, actor, workspace, agency, request_id, "save_request_draft", {"approval_id": approval_id}, trace)

    async def resource(self, actor, workspace, agency, request_id, trace):
        self.store.guard(actor, workspace, f"{agency}:request_profile")
        from .domain import service
        record = self.store.request(actor, workspace, request_id)
        if service(record["payload"]["service_id"])["agency"] != agency:
            raise AppError("permission_denied", "Agency cannot retrieve another agency's request.", 403)
        async with self.connect(actor, workspace, agency, trace) as client:
            result = await client.read_resource(f"municipal://{agency}/requests/{request_id}")
            if len(result.contents) != 1 or not hasattr(result.contents[0], "text"):
                raise AppError("provider_contract", "Agency resource format is invalid.", 502)
            try:
                value = json.loads(result.contents[0].text)
            except json.JSONDecodeError as error:
                raise AppError("provider_contract", "Agency resource JSON is invalid.", 502) from error
            try:
                value = RequestResource.model_validate(value).model_dump(mode="json")
            except ValidationError as error:
                raise AppError("provider_contract", "Agency resource contract is invalid.", 502) from error
            if value["id"] != request_id or value["workspace_id"] != workspace or value["source"]["provider"] != agency or value["service_id"] != record["payload"]["service_id"]:
                raise AppError("provider_contract", "Agency resource scope is invalid.", 502)
            return value
