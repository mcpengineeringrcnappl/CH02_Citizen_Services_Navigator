from datetime import datetime, timedelta, timezone

from .models import AppError, Profile
from .store import USERS, WORKSPACES, Store, authorize

FIXTURE_DATE = "2026-11-07T00:30:00Z"
SERVICES = [
    {"id": "parking-permit", "agency": "permits", "title": "Resident parking permit",
     "description": "Guidance for a fictional residential parking zone.", "documents": ["Sample proof of residence", "Sample vehicle registration"], "fee": 45, "processing_days": 5},
    {"id": "home-improvement", "agency": "permits", "title": "Home improvement permit",
     "description": "A planning checklist for small changes to a fictional home.", "documents": ["Sample site sketch", "Sample ownership statement"], "fee": 120, "processing_days": 15},
    {"id": "housing-support", "agency": "welfare", "title": "Housing support guidance",
     "description": "A synthetic means-tested support screening, not an official decision.", "documents": ["Sample income statement", "Sample tenancy statement"], "fee": 0, "processing_days": 10},
    {"id": "school-meals", "agency": "welfare", "title": "School meals support",
     "description": "Illustrative household screening for a fictional school programme.", "documents": ["Sample household statement", "Sample school reference"], "fee": 0, "processing_days": 7},
]
CASES = [
    {"ref": f"case-{workspace}-{suffix}", "workspace_id": workspace, "agency": agency, "owner": owner,
     "status": "Documents requested" if agency == "permits" else "Under review",
     "next_action": "Review the synthetic document checklist." if agency == "permits" else "Wait for the fictional caseworker review."}
    for workspace, owner in [("north", "alex"), ("south", "riley")]
    for suffix, agency in [("permit", "permits"), ("benefit", "welfare")]
]


def service(service_id):
    item = next((item for item in SERVICES if item["id"] == service_id), None)
    if not item:
        raise AppError("not_found", "Service is not in the approved catalogue.", 404)
    return item


def case_access(actor, workspace, case):
    authorize(actor, workspace)
    if case["workspace_id"] != workspace or (case["owner"] != actor and USERS[actor]["role"] not in ("caseworker", "admin")):
        raise AppError("permission_denied", "This identity cannot access that case.", 403)


def eligible(service_id, profile: Profile):
    rules = []
    if not profile.resident:
        rules.append("Local residency is required by the illustrative rule.")
    if service_id == "parking-permit" and not profile.has_vehicle:
        rules.append("The parking permit requires a vehicle declaration.")
    if service_id in ("housing-support", "school-meals") and profile.annual_income > 18000 * profile.household_size:
        rules.append("Income exceeds the illustrative household threshold.")
    if service_id == "school-meals" and profile.household_size < 2:
        rules.append("A household of at least two is required in this simplified fixture.")
    return {"eligible": not rules, "reasons": rules or ["Your synthetic declarations meet this illustrative screening rule."],
            "rule_version": "demo-1.0", "disclaimer": "Guidance only, not a legal entitlement or government eligibility decision."}


class AgencyDomain:
    def __init__(self, store: Store, actor, workspace, agency, trace):
        authorize(actor, workspace)
        if agency not in ("permits", "welfare"):
            raise AppError("permission_denied", "Agency is not registered.", 403)
        self.store, self.actor, self.workspace, self.agency, self.trace = store, actor, workspace, agency, trace

    def check(self, name, service_id=None):
        self.store.guard(self.actor, self.workspace, f"{self.agency}:{name}")
        if service_id is not None and service(service_id)["agency"] != self.agency:
            raise AppError("permission_denied", "This agency cannot operate on another agency's service.", 403)

    def source(self, label, resource):
        return {"provider": self.agency, "label": label, "uri": f"municipal://{self.agency}/{self.workspace}/{resource}",
                "updated_at": FIXTURE_DATE, "synthetic": True}

    def catalogue(self):
        self.check("service_catalogue")
        return {"services": [item for item in SERVICES if item["agency"] == self.agency], "source": self.source("Service catalogue", "catalogue")}

    def eligibility(self, service_id, profile):
        self.check("eligibility_guidance", service_id)
        return {"eligibility": eligible(service_id, Profile.model_validate(profile)), "source": self.source("Illustrative eligibility rules", "eligibility-v1")}

    def status(self, case_ref):
        self.check("application_status")
        if case_ref is None:
            return {"application": None, "source": self.source("No linked application selected", "cases")}
        case = next((case for case in CASES if case["ref"] == case_ref), None)
        if case is None:
            raise AppError("not_found", "Synthetic case reference not found.", 404)
        if case["agency"] != self.agency:
            raise AppError("permission_denied", "This agency cannot read another agency's case data.", 403)
        case_access(self.actor, self.workspace, case)
        return {"application": case, "source": self.source("Synthetic case status", f"cases/{case_ref}")}

    def appointments(self, service_id):
        self.check("appointment_availability", service_id)
        day = datetime.now(timezone.utc).replace(hour=10, minute=0, second=0, microsecond=0)
        slots = [{"id": f"{self.workspace}-{self.agency}-{offset}", "agency": self.agency,
                  "starts_at": (day + timedelta(days=offset)).isoformat(), "location": f'{WORKSPACES[self.workspace]["name"]} - {self.agency} desk', "synthetic": True}
                 for offset in (2, 4, 7)]
        return {"appointments": slots, "source": self.source("Synthetic appointment availability", "appointments")}

    def referral(self, service_id):
        self.check("agency_referral", service_id)
        return {"referral": {"agency": self.agency, "office": f'{WORKSPACES[self.workspace]["name"]} {self.agency.title()} team',
                             "channel": "Fictional local service desk - no external submission",
                             "next_steps": ["Review the sample document checklist.", "Verify current rules with a real authorized agency before acting.", "Optionally save these notes as a local draft."]},
                "source": self.source("Agency referral", "referral")}

    def request_resource(self, request_id):
        self.check("request_profile")
        record = self.store.request(self.actor, self.workspace, request_id)
        if service(record["payload"]["service_id"])["agency"] != self.agency:
            raise AppError("permission_denied", "This agency cannot retrieve another agency's request.", 403)
        return {"id": record["id"], "service_id": record["payload"]["service_id"], "status": record["status"],
                "workspace_id": self.workspace, "classification": "synthetic citizen request", "source": self.source("Citizen request resource", f"requests/{request_id}")}
