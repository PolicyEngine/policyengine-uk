"""Tax Credit income adds up to the penny, for one claimant or two.

The income is compared with exact limits: £16,190 for the two targeted
childcare criteria, and the income thresholds where the award starts to taper.
The model stores each amount as a 32-bit number, so every total the income
reads has to be added from its parts. The drawn claims below are placed a penny
under, exactly at and a penny over each limit, and worked out here in whole
pence.
"""

import numpy as np
import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import set_model_value

INCOME = "tax_credits_current_year_income"
YEARS = range(2015, 2025)
CLAIMS = 360  # for each year, half of them joint
CHILDCARE_LIMIT = 16_190_00
CHILD = "meets_child_tax_credit_criteria_for_targeted_childcare_entitlement"
WORKING = "meets_working_tax_credit_criteria_for_targeted_childcare_entitlement"
# The most that is drawn for each input, in pounds.
STEP_ONE = {
    "basic_state_pension": 9_000,
    "additional_state_pension": 9_000,
    "widowed_parents_allowance_reported": 5_000,
    "private_pension_income": 20_000,
    "savings_interest_income": 5_000,
    "other_investment_income": 20_000,
    "dividend_income": 5_000,
}
STEP_TWO = {
    "statutory_sick_pay": 5_000,
    "self_employment_income": 20_000,
    "incapacity_benefit_reported": 5_000,
    "esa_contrib_reported": 5_000,
    "miscellaneous_income": 5_000,
}
TAKEN_OFF = {
    "payroll_giving": 2_000,
    "trading_loss": 10_000,
    "employee_pension_contributions_reported": 30_000,
    "personal_pension_contributions": 35_000,
}
OTHER = {
    "property_income": 40_000,
    "property_finance_costs": 40_000,
    "rent_from_boarders_and_lodgers": 9_000,
    "sublet_income": 9_000,
    "gift_aid": 8_000,
    "salary_sacrifice_returned_to_income": 5_000,
}
MOST = {**STEP_ONE, **STEP_TWO, **TAKEN_OFF, **OTHER}
RENT_A_ROOM_LIMIT = 7_500_00
PAY = "employment_income_before_lsr"


def families(joint):
    """A situation with one childless family for each entry in ``joint``."""
    people, benunits, households = {}, {}, {}
    for i, couple in enumerate(joint):
        members = [f"claimant_{i}"] + [f"partner_{i}"] * int(couple)
        for name in members:
            people[name] = {"age": {year: 40 for year in YEARS}}
        people[members[0]]["is_benunit_head"] = {year: True for year in YEARS}
        benunits[f"benunit_{i}"] = {
            "members": members,
            "is_married": {year: bool(couple) for year in YEARS},
        }
        households[f"household_{i}"] = {"members": members}
    return {"people": people, "benunits": benunits, "households": households}


def income_without_pay(drawn, claim, claims):
    """Reg 3 in whole pence, before pay and not floored: the £300 comes off
    step one once, and the deductions off the total."""

    def total(names):
        per_person = sum(drawn[name] for name in names)
        return np.bincount(claim, per_person, claims).round().astype(np.int64)

    let = drawn["property_income"] - drawn["property_finance_costs"]
    lodgers = drawn["rent_from_boarders_and_lodgers"] + drawn["sublet_income"]
    drawn = {
        **drawn,
        "let": np.maximum(let, 0),
        "lodgers": np.maximum(lodgers - RENT_A_ROOM_LIMIT, 0),
        # Net gifts are drawn in fours of pence, so the gross is whole.
        "gross_gifts": drawn["gift_aid"] * 5 // 4,
    }
    step_one = np.maximum(total([*STEP_ONE, "let", "lodgers"]) - 300_00, 0)
    # Pay returned from salary sacrifice is also a member contribution, so it
    # is added and taken off.
    return step_one + total(STEP_TWO) - total([*TAKEN_OFF, "gross_gifts"])


def draw(rng, claim, claims, target):
    """Pence for every input, with the claimants' pay set to reach ``target``."""
    people = len(claim)
    drawn = {
        name: rng.integers(0, most * 100, people) * (rng.random(people) < 0.5)
        for name, most in MOST.items()
    }
    drawn["gift_aid"] -= drawn["gift_aid"] % 4
    pay = target - income_without_pay(drawn, claim, claims)
    # Other income already over the target needs a larger pension payment.
    first = np.flatnonzero(np.diff(claim, prepend=-1))
    pence = rng.integers(0, 100, claims)
    extra = np.where(pay < 0, -pay + pence, 0)
    joint = np.bincount(claim, minlength=claims) == 2
    second = first[joint] + 1
    drawn["personal_pension_contributions"][first] += extra
    pay = pay + extra
    share = np.where(joint, pay // 2 - rng.integers(0, 100, claims), 0)
    share = np.maximum(share, 0)
    drawn[PAY] = np.zeros(people, dtype=np.int64)
    drawn[PAY][first] = pay - share
    drawn[PAY][second] = share[joint]
    # A 32-bit number holds every penny up to £131,072.
    assert max(amounts.max() for amounts in drawn.values()) < 131_072_00
    return drawn


@pytest.fixture(scope="module")
def drawn_claims():
    """One simulation of every drawn claim, and each claim's target in pence."""
    joint = np.arange(CLAIMS) % 2 == 1
    claim = np.repeat(np.arange(CLAIMS), 1 + joint)
    sim = Simulation(situation=families(joint))
    # Six claims in a row (single and joint) share a place against the limit,
    # and the limits take turns.
    place = np.arange(CLAIMS) // 2 % 3 - 1
    limit = np.arange(CLAIMS) // 6 % 4
    rng = np.random.default_rng(2859)
    targets, limits = {}, {}
    for year in YEARS:
        test = sim.tax_benefit_system.parameters(year).gov.dwp.tax_credits.means_test
        exact = np.array(
            [
                CHILDCARE_LIMIT,
                CHILDCARE_LIMIT,
                round(test.income_threshold * 100),
                round(test.income_threshold_CTC_only * 100),
            ]
        )
        limits[year] = exact[limit]
        targets[year] = limits[year] + place
        inputs = draw(rng, claim, CLAIMS, targets[year])
        for name, pence in inputs.items():
            sim.set_input(name, year, pence / 100)
        sim.set_input(
            "rent_a_room_limit", year, np.full(len(claim), RENT_A_ROOM_LIMIT / 100)
        )
        # Awards that isolate each test: Child Tax Credit alone for the first
        # and last limits, Working Tax Credit alone for the others.
        child_only = np.isin(limit, [0, 3])
        for name, value in {
            "child_tax_credit": child_only,
            "working_tax_credit": ~child_only,
            "CTC_maximum_rate": child_only * 3_000,
            "WTC_maximum_rate": ~child_only * 2_000,
            "income_support": 0 * child_only,
            "claimant_or_partner_esa_income": 0 * child_only,
            "claimant_or_partner_jsa_income": 0 * child_only,
            "pension_credit": 0 * child_only,
        }.items():
            sim.set_input(name, year, value.astype(float))
    return sim, targets, limits, limit


@pytest.mark.parametrize("year", YEARS)
def test_income_is_the_exact_sum_of_its_pennies(drawn_claims, year):
    sim, targets, _, _ = drawn_claims
    income = np.asarray(sim.calculate(INCOME, year))
    np.testing.assert_array_equal(income, (targets[year] / 100).astype(np.float32))


@pytest.mark.parametrize("year", YEARS)
def test_childcare_criteria_at_the_penny(drawn_claims, year):
    sim, targets, limits, limit = drawn_claims
    within = targets[year] <= limits[year]
    child = np.asarray(sim.calculate(CHILD, year))
    working = np.asarray(sim.calculate(WORKING, year))
    np.testing.assert_array_equal(child[limit == 0], within[limit == 0])
    np.testing.assert_array_equal(working[limit == 1], within[limit == 1])
    assert within.any() and not within.all()


@pytest.mark.parametrize("year", YEARS)
def test_the_taper_starts_at_the_penny(drawn_claims, year):
    sim, targets, limits, limit = drawn_claims
    award = limit >= 2
    reduction = np.asarray(sim.calculate("tax_credits_reduction", year))[award]
    over = (targets[year] - limits[year])[award] == 1
    # No reduction up to the threshold, and none for the first penny over it:
    # 41% of a penny is rounded down (SI 2002/2008 regs 7(3) and 8(3), Step 6).
    assert over.any() and (reduction == 0).all()


COUPLE = {
    "people": {
        name: {
            "age": {2024: 40},
            "employment_income": {2024: 60_000},
            "employee_pension_contributions_reported": {2024: 2_000.08},
            "personal_pension_contributions": {2024: 33_000.04},
        }
        for name in ("claimant", "partner")
    },
    "benunits": {
        "family": {"members": ["claimant", "partner"], "is_married": {2024: True}},
    },
    "households": {"home": {"members": ["claimant", "partner"]}},
}
PARTS = 70_000.24  # 2 x (2,000.08 + 33,000.04)


def contributions(sim):
    return round(120_000 - float(sim.calculate(INCOME, 2024)[0]), 2)


def couple(**inputs):
    people = {k: {**v, **inputs} for k, v in COUPLE["people"].items()}
    return {**COUPLE, "people": people}


def test_contributions_from_parts():
    assert contributions(Simulation(situation=COUPLE)) == PARTS


@pytest.mark.parametrize("total", [0, 1_000, 35_000.11, 35_000.13])
def test_an_entered_total_counts_as_entered(total):
    # Beside parts that add up to £35,000.12 for each claimant, even where the
    # entry is a penny away from them.
    entered = {"pension_contributions": {2024: total}}
    sim = Simulation(situation=couple(**entered))
    assert contributions(sim) == round(2 * total, 2)
    assert contributions(sim.clone()) == round(2 * total, 2)
    # In a branch, and entered after a calculation from the parts.
    sim = Simulation(situation=COUPLE)
    assert contributions(sim) == PARTS
    branch = sim.get_branch("entered")
    branch.set_input("pension_contributions", 2024, np.full(2, total))
    branch.delete_arrays(INCOME)
    assert contributions(branch) == round(2 * total, 2)
    assert contributions(sim) == PARTS


@pytest.mark.parametrize("total", [12_000, 35_000.11, 35_000.13])
def test_a_total_that_the_model_stores_itself_counts(total):
    sim = Simulation(situation=COUPLE)
    set_model_value(sim, "pension_contributions", 2024, np.full(2, total))
    for copy in (sim, sim.clone(), sim.get_branch("copy")):
        assert contributions(copy) == round(2 * total, 2)


def test_a_reformed_total_counts():
    class capped(Variable):
        value_type = float
        entity = Person
        label = "contributions up to £10,000"
        definition_period = YEAR

        def formula(person, period, parameters):
            paid = add(
                person,
                period,
                ["personal_pension_contributions", "employee_pension_contributions"],
            )
            return min_(paid, 10_000)

    capped.__name__ = "pension_contributions"

    class cap(Reform):
        def apply(self):
            self.update_variable(capped)

    class none(Reform):
        def apply(self):
            self.neutralize_variable("pension_contributions")

    listed = Reform.from_dict(
        {
            "gov.hmrc.pensions.pensions_programs": {
                "2024-01-01.2024-12-31": ["personal_pension_contributions"]
            }
        },
        country_id="uk",
    )
    for reform, expected in ((cap, 20_000), (none, 0), (listed, 66_000.08)):
        sim = Simulation(situation=COUPLE, reform=reform)
        assert contributions(sim) == expected
        assert contributions(sim.baseline) == PARTS
