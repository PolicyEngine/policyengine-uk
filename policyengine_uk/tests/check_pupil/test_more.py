"""More homes: a pension-age couple with Working Tax Credit, and pupils whose
Universal Credit the model works out."""

from pathlib import Path

import pytest

from policyengine_uk import Simulation
from policyengine_uk.system import system

CHANGED = "pension_credit_eligible_housing_costs" in system.variables
SCHOOL = dict(current_education="UPPER_SECONDARY", is_in_full_time_education=True)
READ = (
    "pension_credit",
    "working_tax_credit",
    "universal_credit",
    "housing_benefit",
    "household_net_income",
)


def run(name, year, people, units, home, costs):
    if CHANGED:
        units["a"]["pension_credit_eligible_housing_costs"] = costs
    units["a"]["claims_all_entitled_benefits"] = True
    tables = dict(people=people, benunits=units, households={"h": home})
    home["members"] = list(people)
    sim = Simulation(
        situation={
            e: {
                n: {k: v if k == "members" else {year: v} for k, v in r.items()}
                for n, r in t.items()
            }
            for e, t in tables.items()
        }
    )
    return " ".join(
        f"{v} {float(sim.calculate(v, year)[0]):.2f}/{float(sim.calculate(v, year)[-1]):.2f}"
        for v in READ
    )


@pytest.mark.parametrize("costs", [0, 1040])
@pytest.mark.parametrize("year", [2015, 2018, 2020, 2023])
def test_working_couple(year, costs):
    people = {
        "one": dict(
            age=68,
            employment_income=10_000,
            weekly_hours=16,
            working_tax_credit_reported=1_000,
            is_household_head=True,
            state_pension=0,
        ),
        "two": dict(age=69, state_pension=0),
    }
    home = dict(region="LONDON", tenure_type="OWNED_OUTRIGHT")
    units = {"a": dict(members=["one", "two"], would_claim_uc=False)}
    text = run("couple", year, people, units, home, costs)
    Path(f"/tmp/check_pupil/w{year}{costs}.txt").write_text(
        f"W {year} costs {costs}: {text}"
    )


@pytest.mark.parametrize("claims", [True, False])
@pytest.mark.parametrize("age", [18, 19])
@pytest.mark.parametrize("wages", [0, 300])
def test_pupil_with_claim(age, wages, claims):
    people = {
        "owner": dict(
            age=70,
            state_pension=200 * 52,
            is_household_head=True,
            **{
                **SCHOOL,
                "current_education": "NOT_IN_EDUCATION",
                "is_in_full_time_education": False,
            },
        ),
        "pupil": dict(
            age=age,
            employment_income=wages * 52,
            weekly_hours=20 if wages else 0,
            age_started_or_accepted_current_education_or_training=17,
            **SCHOOL,
        ),
    }
    units = {
        "a": dict(members=["owner"]),
        "b": dict(
            members=["pupil"],
            would_claim_uc=claims,
            claims_all_entitled_benefits=claims,
        ),
    }
    home = dict(region="LONDON", tenure_type="OWNED_OUTRIGHT")
    text = run("pupil", 2026, people, units, home, 150 * 52)
    Path(f"/tmp/check_pupil/x{age}{wages}{claims}.txt").write_text(
        f"X {age} wages {wages} claims {claims}: {text}"
    )
