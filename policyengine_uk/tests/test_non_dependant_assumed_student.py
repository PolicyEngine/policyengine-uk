"""Someone of 18 or 19 with a job and no education entered brings a deduction.

Without an entry, current_education puts everyone of 18 or 19 at university, and a
full-time student brings no non-dependant deduction (HB Regs 2006 reg 74(7)(c) to
(e); SI 2006/214 reg 55(7)(e); SI 2012/2885 Sch 1 para 8(7)(d); SPC Regs 2002 Sch II
para 14(7)(c)). For these deductions the model no longer assumes that of somebody
who works 16 hours a week or more.

It is 2026-27. The owner is 70, single, with a State Pension of £200 a week, so she
gets 238 - 200 = £38 of Pension Credit before housing costs, and that brings full
Housing Benefit and Council Tax Reduction. Her rent is £150 a week and her council
tax £2,000 a year, 2,000 / 52 = £38.46 a week. The other adult earns £300 a week:

- Housing Benefit and Pension Credit deduct £64.35 (£279 to £364.99);
- Council Tax Reduction deducts £10.60 in England (from £279), £10.95 in Scotland
  (from £286) and £13.35 in Wales (from £279).

For fewer hours the model still assumes a student, so there is no deduction.
"""

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data.dataset_schema import UKSingleYearDataset

YEAR = 2026
WORKER = {"age": 18, "weekly_hours": 35, "employment_income": 300 * 52}
FULL_RENT = 150
RENT_LESS_DEDUCTION = 85.65  # 150 - 64.35
FULL_TAX = 38.46
TAX_LESS_DEDUCTION = 27.86  # 38.46 - 10.60
LEFT = {"current_education": "NOT_IN_EDUCATION"}


def for_year(values):
    return {name: {YEAR: value} for name, value in values.items()}


def simulate(*homes, costs=None):
    """One owner and one other adult a home. ``costs`` a week for Pension Credit's
    housing costs; without them the home is rented."""
    people, benunits, households = {}, {}, {}
    if costs is None:
        housing, tenure = {"benunit_rent": 150 * 52}, "RENT_FROM_COUNCIL"
    else:
        housing = {"pension_credit_eligible_housing_costs": costs * 52}
        tenure = "OWNED_OUTRIGHT"
    for number, (adult, home) in enumerate(homes):
        owner, other = f"owner {number}", f"adult {number}"
        people[owner] = for_year(
            {"age": 70, "state_pension": 200 * 52, "is_household_head": True}
        )
        people[other] = for_year(adult)
        benunits[f"owner family {number}"] = {
            "members": [owner],
            **for_year({"claims_all_entitled_benefits": True, **housing}),
        }
        benunits[f"other family {number}"] = {
            "members": [other],
            **for_year({"claims_all_entitled_benefits": False}),
        }
        households[f"home {number}"] = {
            "members": [owner, other],
            **for_year(
                {
                    "council_tax": 2_000,
                    "region": "LONDON",
                    "tenure_type": tenure,
                    **home,
                }
            ),
        }
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )


def weekly(sim, variable, home=0):
    # Two benefit units a home, the owner's first
    entity = sim.tax_benefit_system.get_variable(variable).entity.key
    place = home if entity == "household" else 2 * home
    return round(float(sim.calculate(variable, YEAR)[place]) / 52, 2)


def rent_and_tax(sim, home=0):
    return (
        weekly(sim, "housing_benefit", home),
        weekly(sim, "council_tax_reduction", home),
    )


DEDUCTED = (RENT_LESS_DEDUCTION, TAX_LESS_DEDUCTION)
NOT_DEDUCTED = (FULL_RENT, FULL_TAX)


@pytest.mark.parametrize(
    "change, expected",
    [
        ({}, DEDUCTED),
        ({"age": 19}, DEDUCTED),
        # From 20 the model never assumed that somebody studies
        ({"age": 20}, DEDUCTED),
        # "Not less than 16 hours a week"
        ({"weekly_hours": 16}, DEDUCTED),
        ({"weekly_hours": 15.99}, NOT_DEDUCTED),
        ({"weekly_hours": 0}, NOT_DEDUCTED),
        # Under 18 nobody brings a deduction
        ({"age": 17}, NOT_DEDUCTED),
        # An entry wins, whichever way it points
        (LEFT, DEDUCTED),
        ({"current_education": "TERTIARY"}, NOT_DEDUCTED),
        ({"current_education": "POST_SECONDARY"}, NOT_DEDUCTED),
        ({"in_HE": True}, NOT_DEDUCTED),
        ({"is_in_full_time_education": True}, NOT_DEDUCTED),
        ({"is_in_non_advanced_education": True}, NOT_DEDUCTED),
        ({"is_in_approved_training": True}, NOT_DEDUCTED),
        ({"is_qualifying_young_person_for_child_benefit": True}, NOT_DEDUCTED),
        # Until the terminal date they count for Child Benefit, but have left
        ({"is_before_child_benefit_terminal_date": True}, DEDUCTED),
    ],
    ids=str,
)
def test_housing_benefit_and_council_tax_reduction(change, expected):
    assert rent_and_tax(simulate(({**WORKER, **change}, {}))) == pytest.approx(
        expected, abs=0.011
    )


@pytest.mark.parametrize(
    "region, tax",
    # 38.46 - 10.95 and 38.46 - 13.35
    [("SCOTLAND", 27.51), ("WALES", 25.11)],
)
def test_each_nation(region, tax):
    home = {"region": region}
    assert rent_and_tax(simulate((WORKER, home))) == pytest.approx(
        (RENT_LESS_DEDUCTION, tax), abs=0.011
    )
    student = {**WORKER, "in_HE": True}
    assert rent_and_tax(simulate((student, home))) == pytest.approx(
        NOT_DEDUCTED, abs=0.011
    )


def test_northern_ireland_housing_benefit():
    sim = simulate((WORKER, {"region": "NORTHERN_IRELAND"}))
    assert weekly(sim, "housing_benefit") == RENT_LESS_DEDUCTION


SCHOOL_LEAVER = {"age": 18, "weekly_hours": 37, "employment_income": 420 * 52}


@pytest.mark.parametrize(
    "adult, costs, award",
    [
        # The homes of issue #3809, part 1. An apprentice: the £64.35 deduction
        # stops at the £40 of costs.
        (WORKER, 40, 38),
        # £420 is in the band from £365: 38 + 150 - 105.20
        (SCHOOL_LEAVER, 150, 82.80),
        ({**SCHOOL_LEAVER, "age": 19}, 150, 82.80),
        ({**SCHOOL_LEAVER, "age": 20}, 150, 82.80),
        ({**SCHOOL_LEAVER, "weekly_hours": 16}, 150, 82.80),
        ({**SCHOOL_LEAVER, "weekly_hours": 15.99}, 150, 188),
        ({**SCHOOL_LEAVER, "in_HE": True}, 150, 188),
        ({**SCHOOL_LEAVER, "is_in_full_time_education": True}, 150, 188),
        ({**SCHOOL_LEAVER, "current_education": "TERTIARY"}, 150, 188),
        ({**SCHOOL_LEAVER, **LEFT}, 150, 82.80),
        # Under 19 only advanced education makes a full-time student here (Income
        # Support Regs 1987 reg 61(1)), so a trainee brings a deduction.
        ({**SCHOOL_LEAVER, "is_in_approved_training": True}, 150, 82.80),
    ],
    ids=str,
)
def test_pension_credit_housing_costs(adult, costs, award):
    assert weekly(simulate((adult, {}), costs=costs), "pension_credit") == award


def test_housing_benefit_and_pension_credit_never_both_deduct():
    # SPC Regs 2002 Sch II para 14(7)(dd): a tenant with £40 of service charges.
    # Housing Benefit is 150 - 64.35, and Pension Credit 38 + 40.
    sim = simulate((WORKER, {}))
    sim.set_input("pension_credit_eligible_housing_costs", YEAR, [40 * 52, 0])
    assert weekly(sim, "housing_benefit") == RENT_LESS_DEDUCTION
    assert weekly(sim, "pension_credit") == 78


def test_the_default_for_everything_else_is_unchanged():
    sim = simulate((WORKER, {}))
    assert sim.calculate("current_education", YEAR)[1] == "TERTIARY"


@pytest.mark.parametrize("worker_first", [True, False])
@pytest.mark.parametrize(
    "entry",
    [
        {"current_education": "TERTIARY"},
        LEFT,
        {"in_HE": True},
        {"is_in_full_time_education": True},
        {"is_in_non_advanced_education": True},
        {"is_in_approved_training": True},
    ],
    ids=str,
)
def test_an_entry_in_another_home_leaves_a_workers_deduction(entry, worker_first):
    # Inputs are whole arrays, so somebody's entry gives everyone a value.
    homes = [(SCHOOL_LEAVER, {}), ({**SCHOOL_LEAVER, **entry}, {})]
    home = 0
    if not worker_first:
        homes.reverse()
        home = 1
    # 150 - 105.20, and 38.46 - 10.60
    assert rent_and_tax(simulate(*homes), home) == pytest.approx(
        (44.80, TAX_LESS_DEDUCTION), abs=0.011
    )
    assert weekly(simulate(*homes, costs=150), "pension_credit", home) == 82.80


def test_enrolment_in_a_dataset_is_an_entry():
    # Two homes with a claimant and a worker of 18, one a student in the data.
    dataset = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2, 3, 4],
                "person_benunit_id": [1, 2, 3, 4],
                "person_household_id": [1, 1, 2, 2],
                "age": [70.0, 18.0, 70.0, 18.0],
                "hours_worked": [0.0, 35.0 * 52, 0.0, 35.0 * 52],
                "employment_income": [0.0, 15_600.0, 0.0, 15_600.0],
                "current_education": [
                    "NOT_IN_EDUCATION",
                    "TERTIARY",
                    "NOT_IN_EDUCATION",
                    "NOT_IN_EDUCATION",
                ],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2, 3, 4]}),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "region": ["LONDON", "LONDON"],
                "tenure_type": ["RENT_FROM_COUNCIL", "RENT_FROM_COUNCIL"],
                "council_tax": [2_000.0, 2_000.0],
                "rent": [7_800.0, 7_800.0],
                "household_weight": [1.0, 1.0],
            }
        ),
        fiscal_year=2025,
    )
    sim = Simulation(dataset=dataset)
    exempt = np.asarray(sim.calculate("housing_benefit_non_dep_deduction_exempt", YEAR))
    assert list(exempt[[1, 3]]) == [True, False]
