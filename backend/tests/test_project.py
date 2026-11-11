from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import AsyncMock
import uuid

import psycopg
import pytest

from app.domain import AgencyDomain
from app.mcp_adapter import MCPAdapter, PROTOCOL
from app.models import AppError
from app.store import Store


def consult(client, service="parking-permit", case=None, key=None):
    response = client.post("/api/v1/requests", headers={"Idempotency-Key": key or uuid.uuid4().hex},
                           json={"workspace_id": "north", "service_id": service, "case_ref": case})
    assert response.status_code == 200, response.text
    return response.json()


def preview(client, record):
    response = client.post(f'/api/v1/requests/{record["id"]}/preview',
                           json={"workspace_id": "north", "appointment_id": record["result"]["appointments"][0]["id"]})
    assert response.status_code == 200, response.text
    assert "snapshot_hash" not in response.json()
    return response.json()


@pytest.mark.parametrize("service,agency,case", [
    ("parking-permit", "permits", "case-north-permit"), ("home-improvement", "permits", None),
    ("housing-support", "welfare", "case-north-benefit"), ("school-meals", "welfare", None),
])
def test_actual_langgraph_and_sdk_journeys(client, service, agency, case):
    record = consult(client, service, case)
    result = record["result"]
    assert record["status"] == "completed"
    assert len(result["sources"]) == 5
    assert len(result["workflow_steps"]) == 6
    assert len(record["invocations"]) == 5
    assert {call["provider"] for call in record["invocations"]} == {agency}
    assert all(call["outcome"] == "completed" and call["protocol"] == PROTOCOL for call in record["invocations"])
    assert all(source["synthetic"] and source["provider"] == agency for source in result["sources"])
    assert (result["application"] is not None) == (case is not None)
    resource = client.get(f'/api/v1/resources/{agency}', params={"workspace_id": "north", "request_id": record["id"]})
    assert resource.status_code == 200, resource.text
    assert resource.json()["id"] == record["id"]
    other = "welfare" if agency == "permits" else "permits"
    assert client.get(f'/api/v1/resources/{other}', params={"workspace_id": "north", "request_id": record["id"]}).status_code == 403


def test_real_discovery_and_openapi(client):
    response = client.get("/api/v1/capabilities", params={"workspace_id": "north"})
    assert response.status_code == 200, response.text
    capabilities = response.json()["capabilities"]
    assert len(capabilities) == 16
    assert len({capability["id"] for capability in capabilities}) == 16
    assert sum(capability["side_effect"] for capability in capabilities) == 2
    assert {capability["kind"] for capability in capabilities} == {"tool", "resource", "prompt"}
    spec = client.get("/openapi.json").json()
    assert sum(len(methods) for methods in spec["paths"].values()) == 19
    for methods in spec["paths"].values():
        for operation in methods.values():
            assert operation["summary"] and operation["tags"]
            assert operation["responses"]["200"]["content"]["application/json"]["schema"]
            assert operation["responses"]["422"]["content"]["application/json"]["schema"]["$ref"].endswith("/ErrorOut")
    assert client.get("/docs").status_code == 200


def test_idempotency_and_exactly_once_draft(client):
    record = consult(client, key="consistent-input-key")
    assert consult(client, key="consistent-input-key")["id"] == record["id"]
    assert client.post("/api/v1/requests", headers={"Idempotency-Key": "consistent-input-key"},
                       json={"workspace_id": "north", "service_id": "housing-support"}).status_code == 409
    approval = preview(client, record)
    assert preview(client, record)["id"] == approval["id"]
    path = f'/api/v1/approvals/{approval["id"]}/decision'
    first = client.post(path, json={"decision": "approve"})
    assert first.status_code == 200, first.text
    second = client.post(path, json={"decision": "approve"}).json()
    assert second["draft_id"] == first.json()["draft_id"]
    assert second["duplicate_protected"]
    history = client.get("/api/v1/history", params={"workspace_id": "north"}).json()
    assert len(history["drafts"]) == 1
    assert sum(entry["action"] == "save_guidance_draft" for entry in history["audit"]) == 1
    assert client.post(path, json={"decision": "reject"}).status_code == 409


def test_rejection_expiration_and_invalid_slot(client):
    record = consult(client)
    assert client.post(f'/api/v1/requests/{record["id"]}/preview',
                       json={"workspace_id": "north", "appointment_id": "foreign-slot"}).status_code == 422
    first = preview(client, record)
    path = f'/api/v1/approvals/{first["id"]}/decision'
    assert client.post(path, json={"decision": "reject"}).json()["status"] == "rejected"
    assert client.post(path, json={"decision": "approve"}).status_code == 409
    second = preview(client, record)
    assert second["id"] != first["id"]
    with client.app.state.store.connect() as db:
        db.execute("UPDATE approvals SET expires_at='2000-01-01T00:00:00+00:00' WHERE id=%s", (second["id"],))
    assert client.post(f'/api/v1/approvals/{second["id"]}/decision', json={"decision": "approve"}).status_code == 409
    assert client.get("/api/v1/history", params={"workspace_id": "north"}).json()["drafts"] == []


def test_actor_municipality_case_and_admin_boundaries(client):
    record = consult(client)
    assert client.get("/api/v1/history", params={"workspace_id": "south"}).status_code == 403
    assert client.get("/api/v1/admin/capabilities", params={"workspace_id": "north"}).status_code == 403
    assert client.get("/api/v1/telemetry").status_code == 403
    for case in ("case-south-permit", "case-north-benefit"):
        assert client.post("/api/v1/requests", headers={"Idempotency-Key": uuid.uuid4().hex},
                           json={"workspace_id": "north", "service_id": "parking-permit", "case_ref": case}).status_code == 403
    client.post("/api/v1/session", json={"identity": "maya"})
    assert client.get(f'/api/v1/requests/{record["id"]}', params={"workspace_id": "north"}).status_code == 404
    assert len(client.get("/api/v1/cases", params={"workspace_id": "north"}).json()["cases"]) == 2
    assert client.get("/api/v1/telemetry").status_code == 200


def test_write_and_error_contracts(client):
    response = client.post("/api/v1/session", json={"identity": "alex"}, headers={"Origin": "https://unapproved.invalid"})
    assert response.status_code == 403
    assert set(response.json()["error"]) == {"category", "message", "retryable", "correlation_id"}
    client.headers.pop("X-Requested-With")
    assert client.post("/api/v1/session", json={"identity": "alex"}).status_code == 403
    client.headers["X-Requested-With"] = "civic"
    assert client.post("/api/v1/requests", json={"workspace_id": "north", "service_id": "parking-permit"}).status_code == 422
    response = client.post("/api/v1/session", json={"identity": "alex"}, headers={"Origin": "http://localhost:5174"})
    assert response.status_code == 200
    assert "HttpOnly" in response.headers["set-cookie"] and "SameSite=strict" in response.headers["set-cookie"]
    assert client.delete("/api/v1/session").status_code == 200
    assert client.get("/api/v1/history", params={"workspace_id": "north"}).status_code == 401


def test_policy_failures_are_persisted_and_feedback_is_validated(client):
    client.post("/api/v1/session", json={"identity": "maya"})
    response = client.patch("/api/v1/admin/capabilities/permits:eligibility_guidance",
                            json={"workspace_id": "north", "enabled": False})
    assert response.status_code == 200
    client.post("/api/v1/session", json={"identity": "alex"})
    response = client.post("/api/v1/requests", headers={"Idempotency-Key": uuid.uuid4().hex},
                           json={"workspace_id": "north", "service_id": "parking-permit"})
    assert response.status_code == 409, response.text
    history = client.get("/api/v1/history", params={"workspace_id": "north"}).json()
    assert history["requests"][0]["status"] == "failed"
    assert client.post(f'/api/v1/requests/{history["requests"][0]["id"]}/feedback',
                       json={"workspace_id": "north", "rating": "unsafe", "reason": " "}).status_code == 422
    assert client.post(f'/api/v1/requests/{history["requests"][0]["id"]}/feedback',
                       json={"workspace_id": "north", "rating": "unsafe", "reason": "Fixture review"}).status_code == 200


@pytest.mark.asyncio
async def test_direct_mcp_agency_isolation(database_url):
    store = Store(database_url)
    store.initialize()
    adapter = MCPAdapter(store)
    async with adapter.connect("maya", "north", "permits", "test-agency-trace") as client:
        with pytest.raises(AppError) as error:
            await adapter.invoke(client, "maya", "north", "permits", "test-record", "application_status",
                                 {"case_ref": "case-north-benefit"}, "test-agency-trace")
        assert error.value.status == 403
    with pytest.raises(AppError):
        AgencyDomain(store, "alex", "north", "welfare", "trace").status("case-south-benefit")


def test_concurrent_saves_and_atomic_audit_rollback(client, monkeypatch):
    record = consult(client)
    approval = preview(client, record)
    store = client.app.state.store
    store.decide("alex", approval["id"], "approve", "trace")
    original = store.write_audit
    def fail_audit(*_):
        raise psycopg.OperationalError("test audit failure")
    monkeypatch.setattr(store, "write_audit", fail_audit)
    with pytest.raises(psycopg.OperationalError):
        store.save("alex", "north", "permits", approval["id"], "trace")
    with store.connect() as db:
        assert db.execute("SELECT count(*) AS count FROM drafts").fetchone()["count"] == 0
    monkeypatch.setattr(store, "write_audit", original)
    with ThreadPoolExecutor(max_workers=3) as pool:
        saves = list(pool.map(lambda _: store.save("alex", "north", "permits", approval["id"], "trace"), range(3)))
    assert len({item["draft_id"] for item in saves}) == 1
    assert sum(not item["duplicate_protected"] for item in saves) == 1
    with pytest.raises(AppError) as error:
        store.save("alex", "north", "welfare", approval["id"], "trace")
    assert error.value.status == 403
    async def wrong_agency():
        adapter = MCPAdapter(store)
        async with adapter.connect("alex", "north", "welfare", "trace") as sdk:
            return await adapter.invoke(sdk, "alex", "north", "welfare", record["id"], "save_request_draft", {"approval_id": approval["id"]}, "trace")
    import asyncio
    with pytest.raises(AppError) as error:
        asyncio.run(wrong_agency())
    assert error.value.status == 403


@pytest.mark.asyncio
async def test_malformed_provider_output_is_categorized(database_url):
    store = Store(database_url)
    store.initialize()
    client = SimpleNamespace(call_tool=AsyncMock(return_value=SimpleNamespace(is_error=False, structured_content={"wrong": True})))
    with pytest.raises(AppError) as error:
        await MCPAdapter(store).invoke(client, "alex", "north", "permits", "test-record", "service_catalogue", {}, "trace")
    assert error.value.status == 502
