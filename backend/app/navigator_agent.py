from typing import TypedDict

from langchain.tools import tool
from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context
from pydantic import JsonValue, ValidationError

from .domain import service
from .mcp_adapter import PROTOCOL
from .models import AppError, Consultation, Guidance


class NavigationState(TypedDict):
    parts: dict[str, dict[str, JsonValue]]
    steps: list[str]
    guidance: dict[str, JsonValue]


class NavigatorAgent:
    """A deterministic LangGraph host workflow, not an autonomous LLM agent."""

    def __init__(self, adapter):
        self.adapter = adapter

    async def run(self, actor: str, body: Consultation, request_id: str, trace: str) -> Guidance:
        agency = service(body.service_id)["agency"]
        async with self.adapter.connect(actor, body.workspace_id, agency, trace) as client:
            self.adapter.store.guard(actor, body.workspace_id, f"{agency}:guided_service")
            await client.get_prompt("guided_service", {"service_id": body.service_id})

            @tool
            async def municipal_lookup(name: str, arguments: dict[str, JsonValue]) -> dict[str, JsonValue]:
                """Invoke a read-only municipal capability within the host's fixed agency and identity scope."""
                if name not in {"service_catalogue", "eligibility_guidance", "application_status", "appointment_availability", "agency_referral"}:
                    raise AppError("permission_denied", "The guidance graph cannot invoke write tools.", 403)
                return await self.adapter.invoke(client, actor, body.workspace_id, agency, request_id, name, arguments, trace)

            graph = StateGraph(NavigationState)
            steps = [
                ("catalogue_lookup", "service_catalogue", {}),
                ("eligibility_check", "eligibility_guidance", {"service_id": body.service_id, "profile": body.profile.model_dump()}),
                ("case_lookup", "application_status", {"case_ref": body.case_ref}),
                ("appointment_lookup", "appointment_availability", {"service_id": body.service_id}),
                ("agency_referral", "agency_referral", {"service_id": body.service_id}),
            ]

            def node(name, method, arguments):
                async def execute(state):
                    result = await municipal_lookup.ainvoke({"name": method, "arguments": arguments})
                    return {"parts": {**state["parts"], method: result}, "steps": [*state["steps"], name]}
                return execute

            previous = START
            for name, method, arguments in steps:
                graph.add_node(name, node(name, method, arguments))
                graph.add_edge(previous, name)
                previous = name

            def compose(state):
                parts = state["parts"]
                selected = next((item for item in parts["service_catalogue"]["services"] if item["id"] == body.service_id), None)
                if not selected:
                    raise AppError("provider_contract", "Requested service is absent from the agency catalogue.", 502)
                documents = [Document(page_content=str(part), metadata=part["source"]) for part in parts.values()]
                prompt = ChatPromptTemplate.from_messages([
                    ("system", "Use synthetic source evidence only. Guidance is not a government decision. Do not submit or book anything."),
                    ("human", "Summarize the bounded workflow for {service_title} using {source_count} sources."),
                ])
                formatted = prompt.invoke({"service_title": selected["title"], "source_count": len(documents)})
                if len(formatted.to_messages()) != 2:
                    raise AppError("provider_contract", "Governed composition template is invalid.", 502)
                result = {"service": selected, "eligibility": parts["eligibility_guidance"]["eligibility"],
                          "application": parts["application_status"]["application"], "appointments": parts["appointment_availability"]["appointments"],
                          "referral": parts["agency_referral"]["referral"], "sources": [document.metadata for document in documents],
                          "summary": f'{selected["title"]}: illustrative screening, agency-owned case context, sample appointment choices and next steps. No government decision or submission.',
                          "workflow_steps": [*state["steps"], "compose_guidance"], "protocol_version": PROTOCOL, "template_version": "1.0",
                          "limitations": "Synthetic fixtures. Rules and fees are illustrative. No external LLM, legal entitlement, appointment booking or official submission."}
                try:
                    validated = Guidance.model_validate(result)
                except ValidationError as error:
                    raise AppError("provider_contract", "Agency outputs did not match the guidance contract.", 502) from error
                return {"guidance": validated.model_dump(mode="json"), "steps": result["workflow_steps"]}

            graph.add_node("compose_guidance", compose)
            graph.add_edge(previous, "compose_guidance")
            graph.add_edge("compose_guidance", END)
            with tracing_context(enabled=False):
                output = await graph.compile().ainvoke({"parts": {}, "steps": [], "guidance": {}}, config={"recursion_limit": 12})
            return Guidance.model_validate(output["guidance"])
