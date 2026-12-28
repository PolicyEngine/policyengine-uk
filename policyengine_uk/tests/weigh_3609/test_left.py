"""Homes for the follow-up issue: a tenant or owner of 70 in London, 2026-27."""

from pathlib import Path

import pytest

from policyengine_uk import Simulation

STUDY = {"current_education": "TERTIARY", "is_in_full_time_education": False}
NONE = {"current_education": "NOT_IN_EDUCATION", "is_in_full_time_education": False}
PART = {"age": 30, "employment_income": 400 * 52, "weekly_hours": 37}
UC = {"age": 30, "employment_income": 470 * 52, "weekly_hours": 37, **NONE}
PENSION = {"state_pension": 200 * 52}
# name: (year, owner, other adult, family of the other, home, costs a week)
HOMES = {
    "part-time student": (2026, PENSION, {**PART, **STUDY}, {}, {"rent": 7800}, 40),
    "same, not in education": (2026, PENSION, {**PART, **NONE}, {}, {"rent": 7800}, 40),
    "award of 30 entered": (2026, PENSION, {**UC, "universal_credit_reported": 1560}, {"would_claim_uc": True}, {"rent": 7800}, 40),
    "same, 30 more wages": (2026, PENSION, {**UC, "employment_income": 500 * 52}, {}, {"rent": 7800}, 40),
    "apprentice 18 blank": (2026, PENSION, {"age": 18, "employment_income": 15600, "weekly_hours": 35}, {}, {}, 40),
    "apprentice 18 entered": (2026, PENSION, {"age": 18, "employment_income": 15600, "weekly_hours": 35, **NONE}, {}, {}, 40),
    "leaver 18 blank": (2026, PENSION, {"age": 18, "employment_income": 420 * 52, "weekly_hours": 37}, {}, {}, 150),
    "leaver 18 entered": (2026, PENSION, {"age": 18, "employment_income": 420 * 52, "weekly_hours": 37, **NONE}, {}, {}, 150),
    "leaver 19 blank": (2026, PENSION, {"age": 19}, {}, {}, 40),
    "leaver 19 entered": (2026, PENSION, {"age": 19, **NONE}, {}, {}, 40),
    "savings 17,000": (2026, PENSION, {"age": 40, "employment_income": 20800, "weekly_hours": 37, **NONE}, {}, {"rent": 7800, "savings": 17000}, 0),
    "savings 17,000, hers": (2026, {**PENSION}, {"age": 40, "employment_income": 20800, "weekly_hours": 37, **NONE}, {}, {"rent": 7800, "savings": 17000, "hers": 17000}, 0),
    "savings 17,000, pension 250": (2026, {"state_pension": 250 * 52}, {"age": 40, "employment_income": 20800, "weekly_hours": 37, **NONE}, {}, {"rent": 7800, "savings": 17000}, 0),
    "savings 17,000, pension 250, hers": (2026, {"state_pension": 250 * 52}, {"age": 40, "employment_income": 20800, "weekly_hours": 37, **NONE}, {}, {"rent": 7800, "savings": 17000, "hers": 17000}, 0),
}  # fmt: skip


@pytest.mark.parametrize("name", HOMES)
def test_left(name):
    year, owner, other, family, home, costs = HOMES[name]
    home = dict(home)
    hers = home.pop("hers", None)
    unit = {"claims_all_entitled_benefits": True}
    if hers is not None:
        unit["benunit_reported_capital"] = hers
    dated = lambda facts: {k: {year: v} for k, v in facts.items()}  # noqa: E731
    line = []
    for entered in (0, costs):
        sim = Simulation(
            situation={
                "people": {
                    "owner": dated({"age": 70, "is_household_head": True, **owner}),
                    "other": dated(other),
                },
                "benunits": {
                    "a": {
                        "members": ["owner"],
                        **dated(
                            {
                                **unit,
                                "pension_credit_eligible_housing_costs": entered * 52,
                            }
                        ),
                    },
                    "b": {
                        "members": ["other"],
                        **dated(
                            {
                                "claims_all_entitled_benefits": False,
                                "would_claim_uc": False,
                                **family,
                            }
                        ),
                    },
                },
                "households": {
                    "h": {
                        "members": ["owner", "other"],
                        **dated(
                            {
                                "region": "LONDON",
                                "tenure_type": "RENT_FROM_HA"
                                if home.get("rent")
                                else "OWNED_OUTRIGHT",
                                **home,
                            }
                        ),
                    }
                },
            }
        )
        line.append(
            f"costs {entered}: "
            + " ".join(
                f"{v} {float(sim.calculate(v, year)[0]) / 52:.2f}"
                for v in (
                    "pension_credit",
                    "housing_benefit",
                    "housing_benefit_non_dep_deductions",
                )
            )
        )
    Path(f"/tmp/weigh_3609/left{list(HOMES).index(name):02d}.txt").write_text(
        f"LEFT {name} | " + " | ".join(line)
    )
