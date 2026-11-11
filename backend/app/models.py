from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue

Agency = Literal["permits", "welfare"]
ServiceId = Literal["parking-permit", "home-improvement", "housing-support", "school-meals"]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AppError(Exception):
    def __init__(self, category: str, message: str, status: int = 400, retryable: bool = False):
        super().__init__(message)
        self.category, self.message, self.status, self.retryable = category, message, status, retryable


class ErrorDetail(Contract):
    category: str
    message: str
    retryable: bool
    correlation_id: str


class ErrorOut(Contract):
    error: ErrorDetail


class ProviderError(Contract):
    category: str
    message: str
    status: int = Field(ge=400, le=599)
    retryable: bool


class LoginInput(Contract):
    identity: Literal["alex", "riley", "jordan", "maya"]


class Profile(Contract):
    resident: bool = True
    annual_income: int = Field(default=24000, ge=0, le=200000)
    household_size: int = Field(default=2, ge=1, le=8)
    has_vehicle: bool = True


class Consultation(Contract):
    workspace_id: Literal["north", "south"]
    service_id: ServiceId
    case_ref: str | None = Field(default=None, pattern=r"^case-(north|south)-(permit|benefit)$")
    profile: Profile = Field(default_factory=Profile)
    question: str = Field(default="", max_length=500)


class Source(Contract):
    provider: Agency
    label: str
    uri: str
    updated_at: str
    synthetic: bool = True


class Service(Contract):
    id: ServiceId
    agency: Agency
    title: str
    description: str
    documents: list[str]
    fee: int
    processing_days: int


class Eligibility(Contract):
    eligible: bool
    reasons: list[str]
    rule_version: str
    disclaimer: str


class Case(Contract):
    ref: str
    workspace_id: str
    agency: Agency
    owner: str
    status: str
    next_action: str


class Slot(Contract):
    id: str
    agency: Agency
    starts_at: str
    location: str
    synthetic: bool = True


class Referral(Contract):
    agency: Agency
    office: str
    channel: str
    next_steps: list[str]


class Guidance(Contract):
    service: Service
    eligibility: Eligibility
    application: Case | None
    appointments: list[Slot]
    referral: Referral
    sources: list[Source]
    summary: str
    workflow_steps: list[str]
    protocol_version: str
    template_version: str
    limitations: str


class CataloguePart(Contract):
    services: list[Service]
    source: Source


class EligibilityPart(Contract):
    eligibility: Eligibility
    source: Source


class StatusPart(Contract):
    application: Case | None
    source: Source


class AppointmentsPart(Contract):
    appointments: list[Slot]
    source: Source


class ReferralPart(Contract):
    referral: Referral
    source: Source


class RequestResource(Contract):
    id: str
    service_id: ServiceId
    status: Literal["processing", "completed", "failed"]
    workspace_id: Literal["north", "south"]
    classification: str
    source: Source


class RequestOut(Contract):
    id: str
    actor: str
    workspace: str
    status: Literal["processing", "completed", "failed"]
    payload: Consultation
    result: Guidance | None
    error: dict[str, JsonValue] | None
    created_at: str
    correlation_id: str
    invocations: list[dict[str, JsonValue]] = Field(default_factory=list)


class Capability(Contract):
    id: str
    name: str
    kind: Literal["tool", "resource", "prompt"]
    provider: Agency
    description: str
    input_schema: dict[str, JsonValue]
    uri: str | None
    owner: str
    enabled: bool
    approved: bool = True
    side_effect: bool
    protocol_version: str


class CapabilitiesOut(Contract):
    capabilities: list[Capability]


class PreviewInput(Contract):
    workspace_id: Literal["north", "south"]
    appointment_id: str | None = Field(default=None, max_length=80)


class ApprovalOut(Contract):
    id: str
    request_id: str
    actor: str
    workspace: str
    snapshot: dict[str, JsonValue]
    status: str
    created_at: str
    expires_at: str
    explanation: str


class DecisionInput(Contract):
    decision: Literal["approve", "reject"]


class DecisionOut(Contract):
    status: str
    draft_id: str | None = None
    duplicate_protected: bool = False


class StatusOut(Contract):
    status: str


class FeedbackInput(Contract):
    workspace_id: Literal["north", "south"]
    rating: Literal["helpful", "incorrect", "unsafe"]
    reason: str = Field(default="", max_length=500)


class PolicyInput(Contract):
    workspace_id: Literal["north", "south"]
    enabled: bool


class User(Contract):
    id: str
    name: str
    role: Literal["citizen", "caseworker", "admin"]
    workspaces: list[str]


class UsersOut(Contract):
    identities: list[User]
    mode: str


class Workspace(Contract):
    id: str
    name: str
    description: str


class WorkspacesOut(Contract):
    workspaces: list[Workspace]


class ServicesOut(Contract):
    services: list[Service]


class CasesOut(Contract):
    cases: list[Case]


class HistoryOut(Contract):
    requests: list[dict[str, JsonValue]]
    drafts: list[dict[str, JsonValue]]
    audit: list[dict[str, JsonValue]]


class HealthOut(Contract):
    status: str
    database_engine: Literal["PostgreSQL"]
    protocol_version: str
    mcp_sdk: str
    providers: list[Agency]
    orchestration: str
    mode: str
