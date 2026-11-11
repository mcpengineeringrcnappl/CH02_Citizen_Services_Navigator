import pytest
from pydantic import ValidationError

from app.domain import CASES, eligible, case_access, service
from app.models import AppError, Consultation, Profile
from app.store import authorize, fingerprint


@pytest.mark.parametrize("service_id,profile,expected", [
    ("parking-permit", Profile(), True),
    ("parking-permit", Profile(has_vehicle=False), False),
    ("home-improvement", Profile(resident=False), False),
    ("housing-support", Profile(annual_income=36000, household_size=2), True),
    ("housing-support", Profile(annual_income=36001, household_size=2), False),
    ("school-meals", Profile(annual_income=0, household_size=1), False),
    ("school-meals", Profile(annual_income=0, household_size=2), True),
])
def test_illustrative_rules(service_id, profile, expected):
    output = eligible(service_id, profile)
    assert output["eligible"] is expected
    assert output["reasons"] and "not a legal entitlement" in output["disclaimer"]


@pytest.mark.parametrize("payload", [{"annual_income": -1}, {"annual_income": 200001}, {"household_size": 0}, {"household_size": 9}, {"unknown": True}])
def test_profile_bounds(payload):
    with pytest.raises(ValidationError):
        Profile(**payload)


def test_unknown_service_and_scope_are_explicit():
    with pytest.raises(AppError) as error:
        service("unknown")
    assert error.value.status == 404
    with pytest.raises(AppError) as error:
        authorize("alex", "south")
    assert error.value.status == 403
    with pytest.raises(AppError):
        case_access("alex", "north", CASES[2])
    case_access("jordan", "north", CASES[0])


def test_typed_consultation_and_stable_fingerprint():
    with pytest.raises(ValidationError):
        Consultation(workspace_id="north", service_id="parking-permit", arbitrary_endpoint="https://example.invalid")
    assert fingerprint({"a": 1, "b": 2}) == fingerprint({"b": 2, "a": 1})
    assert fingerprint({"a": 1}) != fingerprint({"a": 2})
