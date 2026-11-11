import json

from mcp.server.mcpserver.exceptions import ResourceError
from pydantic import JsonValue

from .domain import AgencyDomain
from .mcp_support import READ, WRITE, new_server, result
from .models import AppError, Profile, ServiceId


def build_server(domain: AgencyDomain):
    if domain.agency != "welfare":
        raise AppError("permission_denied", "Welfare server requires welfare-scoped context.", 403)
    server = new_server("welfare")

    @server.tool(annotations=READ, structured_output=True)
    def service_catalogue() -> dict[str, JsonValue]:
        """Discover only the welfare agency's synthetic services."""
        return result(domain.catalogue)

    @server.tool(annotations=READ, structured_output=True)
    def eligibility_guidance(service_id: ServiceId, profile: Profile) -> dict[str, JsonValue]:
        """Evaluate illustrative welfare screening rules, not government eligibility decisions."""
        return result(domain.eligibility, service_id, profile.model_dump())

    @server.tool(annotations=READ, structured_output=True)
    def application_status(case_ref: str | None = None) -> dict[str, JsonValue]:
        """Read an authorized welfare case; permits case access is forbidden."""
        return result(domain.status, case_ref)

    @server.tool(annotations=READ, structured_output=True)
    def appointment_availability(service_id: ServiceId) -> dict[str, JsonValue]:
        """List synthetic welfare appointments without booking anything."""
        return result(domain.appointments, service_id)

    @server.tool(annotations=READ, structured_output=True)
    def agency_referral(service_id: ServiceId) -> dict[str, JsonValue]:
        """Return welfare referral guidance with safe next steps."""
        return result(domain.referral, service_id)

    @server.tool(annotations=WRITE, structured_output=True)
    def save_request_draft(approval_id: str) -> dict[str, JsonValue]:
        """Save one local welfare guidance draft after independent approval. Never submits a benefit application."""
        return result(domain.store.save, domain.actor, domain.workspace, "welfare", approval_id, domain.trace)

    @server.resource("municipal://welfare/requests/{request_id}", name="request_profile", mime_type="application/json")
    def request_profile(request_id: str) -> str:
        """Read an actor-scoped welfare citizen request reference."""
        try:
            return json.dumps(domain.request_resource(request_id))
        except AppError as error:
            raise ResourceError(error.message) from error

    @server.prompt(name="guided_service")
    def guided_service(service_id: ServiceId) -> str:
        """Reviewed welfare workflow template, version 1.0."""
        domain.check("guided_service", service_id)
        return "Template v1.0: cite fixture sources, never claim legal entitlement, preserve case ownership and require approval before saving local notes."

    return server
