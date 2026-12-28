"""One pensioner of 70 in 2026 with £200 a week, £150 of costs, and other people."""

from pathlib import Path

import pytest

from policyengine_uk import Simulation
from policyengine_uk.system import system

CHANGED = "pension_credit_eligible_housing_costs" in system.variables
STARTED = "age_started_or_accepted_current_education_or_training"
UPPER = dict(
    age=18, current_education="UPPER_SECONDARY", is_in_full_time_education=True
)
UNI = dict(age=18, current_education="TERTIARY", is_in_full_time_education=True)
WAGES = dict(weekly_hours=20, employment_income=300 * 52)
CASES = {
    "uni18": [UNI],
    "uni18 with wages": [{**UNI, **WAGES}],
    "uni18, level only": [dict(age=18, current_education="TERTIARY")],
    "uni18, in_HE only": [dict(age=18, in_HE=True)],
    "uni18, in_HE and full-time": [
        dict(age=18, in_HE=True, is_in_full_time_education=True)
    ],
    "uni18, left school this year": [
        {**UNI, "is_before_child_benefit_terminal_date": True}
    ],
    "uni19, left school this year": [
        {**UNI, "age": 19, "is_before_child_benefit_terminal_date": True}
    ],
    "uni19 since 18": [{**UNI, "age": 19, STARTED: 18}],
    "uni18, level and in_HE, left school": [
        {**UNI, "in_HE": True, "is_before_child_benefit_terminal_date": True}
    ],
    "school18, level only": [dict(age=18, current_education="UPPER_SECONDARY")],
    "college18, level only": [dict(age=18, current_education="POST_SECONDARY")],
    "college20 since 17": [
        {**UPPER, "age": 20, "current_education": "POST_SECONDARY", STARTED: 17}
    ],
    "college19, start not entered": [
        {**UPPER, "age": 19, "current_education": "POST_SECONDARY"}
    ],
    "college19 since 18": [
        {**UPPER, "age": 19, "current_education": "POST_SECONDARY", STARTED: 18}
    ],
    "nothing entered 18": [dict(age=18)],
    "nothing entered 19": [dict(age=19)],
    "full-time only 18": [dict(age=18, is_in_full_time_education=True)],
    "left school 18": [dict(age=18, current_education="NOT_IN_EDUCATION")],
    "trainee19 since 18": [
        dict(
            age=19,
            current_education="NOT_IN_EDUCATION",
            is_in_approved_training=True,
            is_in_full_time_education=True,
            **{STARTED: 18},
        )
    ],
    "uni18 and in approved training": [{**UNI, "is_in_approved_training": True}],
    "school18.9": [{**UPPER, "age": 18.9}],
    "uni25 and school18 with wages": [{**UNI, "age": 25}, {**UPPER, **WAGES}],
    "uni25 and uni18 left school": [
        {**UNI, "age": 25},
        {**UNI, **WAGES, "is_before_child_benefit_terminal_date": True},
    ],
}
OWN = {
    "own school18": [UPPER],
    "own uni18": [UNI],
    "own left18": [CASES["left school 18"][0]],
}


def award(people, own=False, year=2026):
    record = {f"p{i}": p for i, p in enumerate(people)}
    owner = dict(age=70, state_pension=200 * 52, is_household_head=True)
    unit = dict(claims_all_entitled_benefits=True)
    if CHANGED:
        unit["pension_credit_eligible_housing_costs"] = 150 * 52
    units = {"owner": dict(members=["owner", *(record if own else [])], **unit)}
    if not own:
        units["other"] = dict(
            members=list(record),
            claims_all_entitled_benefits=False,
            would_claim_uc=False,
            would_claim_child_benefit=False,
        )
    tables = dict(
        people={"owner": owner, **record},
        benunits=units,
        households={
            "home": dict(
                members=["owner", *record],
                region="LONDON",
                tenure_type="OWNED_OUTRIGHT",
            )
        },
    )
    situation = {
        e: {
            n: {k: v if k == "members" else {year: v} for k, v in r.items()}
            for n, r in t.items()
        }
        for e, t in tables.items()
    }
    sim = Simulation(situation=situation)
    return float(sim.calculate("pension_credit", year)[0]) / 52


@pytest.mark.parametrize("name", [*CASES, *OWN])
def test_person(name):
    value = award(CASES.get(name) or OWN[name], name in OWN)
    Path(f"/tmp/check_pupil/p {name}.txt").write_text(f"P {name}: {value:.2f}")
