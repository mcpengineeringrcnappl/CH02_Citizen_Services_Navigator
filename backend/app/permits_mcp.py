import json

from mcp.server.mcpserver.exceptions import ResourceError
from pydantic import JsonValue

from .domain import AgencyDomain
from .mcp_support import READ, WRITE, new_server, result
from .models import AppError, Profile, ServiceId


def build_server(domain: AgencyDomain):
    if domain.agency != "permits":
        raise AppError("permission_denied", "Permit server requires permit-scoped context.", 403)
    server = new_server("permits")

    @server.tool(annotations=READ, structured_output=True)
    def service_catalogue() -> dict[str, JsonValue]:
        """Discover only the permits agency's synthetic services."""
        return result(domain.catalogue)

    @server.tool(annotations=READ, structured_output=True)
    def eligibility_guidance(service_id: ServiceId, profile: Profile) -> dict[str, JsonValue]:
        """Evaluate illustrative permit screening rules, not legal entitlement."""
        return result(domain.eligibility, service_id, profile.model_dump())

    @server.tool(annotations=READ, structured_output=True)
    def application_status(case_ref: str | None = None) -> dict[str, JsonValue]:
        """Read an authorized permits case; welfare case access is forbidden."""
        return result(domain.status, case_ref)

    @server.tool(annotations=READ, structured_output=True)
    def appointment_availability(service_id: ServiceId) -> dict[str, JsonValue]:
        """List synthetic permits appointments without reserving a slot."""
        return result(domain.appointments, service_id)

    @server.tool(annotations=READ, structured_output=True)
    def agency_referral(service_id: ServiceId) -> dict[str, JsonValue]:
        """Return a bounded permits referral and document checklist."""
        return result(domain.referral, service_id)

    @server.tool(annotations=WRITE, structured_output=True)
    def save_request_draft(approval_id: str) -> dict[str, JsonValue]:
        """Save one local permits guidance draft after independent approval. Never submits a permit."""
        return result(domain.store.save, domain.actor, domain.workspace, "permits", approval_id, domain.trace)

    @server.resource("municipal://permits/requests/{request_id}", name="request_profile", mime_type="application/json")
    def request_profile(request_id: str) -> str:
        """Read an actor-scoped permits citizen request reference."""
        try:
            return json.dumps(domain.request_resource(request_id))
        except AppError as error:
            raise ResourceError(error.message) from error

    @server.prompt(name="guided_service")
    def guided_service(service_id: ServiceId) -> str:
        """Reviewed permits workflow template, version 1.0."""
        domain.check("guided_service", service_id)
        return "Template v1.0: present fixture evidence, separate guidance from decisions, preserve agency scope and require approval for local draft writes."

    return server
