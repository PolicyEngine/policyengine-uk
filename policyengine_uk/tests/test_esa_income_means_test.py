"""Income-related ESA on synthetic claims with and without a pensioner."""

import math

import pytest
from hypothesis import example, given, settings, strategies as st
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.model_api import GBP, YEAR, BenUnit, Variable

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def families(year, units, reform=None):
    """Give each family its own household and no Universal Credit claim."""
    people, benunits, households = {}, {}, {}
    for i, (adults, capital) in enumerate(units):
        names = [f"p{i}_{j}" for j in range(len(adults))]
        for name, inputs in zip(names, adults):
            people[name] = {k: {year: v} for k, v in inputs.items()}
        benunits[f"b{i}"] = {
            "members": names,
            "would_claim_uc": {year: False},
            "would_claim_pc": {year: True},
        }
        households[f"h{i}"] = {"members": names, "savings": {year: capital}}
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households},
        reform=reform,
    )


class CountUntaggedMiscellaneousIncome(Reform):
    """The two receipts in this household under Income Support with #3103."""

    def apply(self):
        class income_support_applicable_income(Variable):
            value_type = float
            entity = BenUnit
            label = "Income Support income including untagged receipts"
            definition_period = YEAR
            unit = GBP

            def formula(benunit, period, parameters):
                person = benunit.members
                return benunit.sum(
                    person("state_pension", period)
                    + person("miscellaneous_income_before_trading_allowance", period)
                )

        self.update_variable(income_support_applicable_income)


@pytest.mark.parametrize("reform", [None, CountUntaggedMiscellaneousIncome])
def test_untagged_miscellaneous_income_counts_once(reform):
    claimant = {"age": 60, "esa_income_reported": 3_000, "miscellaneous_income": 7_000}
    partner = {"age": 68, "state_pension": 10_000}
    sim = families(2025, [([claimant, partner], 0)], reform=reform)
    if reform:
        assert sim.calculate("income_support_applicable_income", 2025)[0] == 17_000
    # ESA Regulations 2008 reg 104. £346.60 × 52 less £17,000.
    assert sim.calculate("esa_income", 2025)[0] == pytest.approx(1_023.20, abs=0.01)


def test_esa_limit_respects_the_nearest_pension_override():
    claimant = {"age": 60, "esa_income_reported": 3_000}
    partner = {"age": 68, "state_pension": 10_000}
    sim = families(2025, [([claimant, partner], 0)])
    high = sim.get_branch("esa_income_limit")
    high.set_input("private_pension_income", 2025, [9_000, 0])
    low = high.get_branch("low")
    low.set_input("private_pension_income", 2025, [0, 0])
    assert low.calculate("esa_income", 2025)[0] == 3_000
    assert high.calculate("esa_income", 2025)[0] == 0


@pytest.mark.parametrize(
    "year, pension, private, credit",
    [(2018, 9_000, 1_337, 0.60), (2025, 10_000, 5_423, 0.20)],
)
def test_permitted_earnings_leave_a_shortfall_when_pension_credit_ends(
    year, pension, private, credit
):
    # SPC Sch VI para 5 disregards £520 of £3,120 without ESA. ESA Sch 7
    # para 5 disregards all of it. Crossing the PC threshold can therefore
    # leave £2,600 of earnings that only PC counted.
    claimant = {
        "age": 60,
        "esa_income_reported": 3_000,
        "employment_income": 3_120,
        "hours_worked": 208,
        "private_pension_income": private,
    }
    partner = {
        "age": 66 if year == 2018 else 72,
        "gender": "MALE",
        "date_of_birth": 19520701 if year == 2018 else 19530301,
        "state_pension": pension,
        "pension_credit_reported": int(year == 2025),
    }
    no_work = dict(
        claimant,
        employment_income=0,
        hours_worked=0,
        private_pension_income=private + 2_600,
    )
    sim = families(
        year,
        [
            ([claimant, partner], 0),
            ([dict(claimant, private_pension_income=private + 1), partner], 0),
            ([claimant, dict(partner, state_pension=pension + 1)], 0),
            ([dict(claimant, employment_income=3_121), partner], 0),
            ([claimant, partner], 10_000),
            ([claimant, partner], 10_001),
            ([no_work, partner], 10_000),
            ([no_work, partner], 10_001),
        ],
    )
    assert sim.calculate("pension_credit", year) == pytest.approx(
        [credit, 0, 0, 0, credit, 0, credit, 0], abs=0.01
    )
    # Reg 118. £10,001 attracts 17 × £52 of ESA tariff income.
    gap = 2_600 + credit
    assert sim.calculate("esa_income", year) == pytest.approx(
        [0, gap - 1, gap - 1, gap, 0, gap - 884, 0, 0], abs=0.01
    )


@settings(derandomize=True, max_examples=6, deadline=None)
@given(
    year=st.sampled_from([2018, 2025]),
    pension=st.integers(8_000, 10_000),
    report=st.integers(1, 8_000),
    offset=st.integers(-1_000, 1_000),
)
@example(year=2018, pension=9_000, report=3_000, offset=0)
@example(year=2025, pension=10_000, report=3_000, offset=0)
def test_an_extra_pound_cannot_raise_combined_awards(year, pension, report, offset):
    # SPC Regs 2002 reg 6(1)(a). Include the £1 step across the guarantee
    # in every draw, as well as a step elsewhere on either side. Both tests
    # count the younger partner's private pension in full.
    guarantee = (248.80 if year == 2018 else 346.60) * 52
    boundary = math.floor(guarantee) - pension
    older = {
        "age": 66 if year == 2018 else 72,
        "gender": "MALE",
        "date_of_birth": 19520701 if year == 2018 else 19530301,
        "state_pension": pension,
        # The 2025 couple keeps the SI 2019/37 art 4 saving.
        "pension_credit_reported": int(year == 2025),
    }
    units = []
    for start in (boundary, boundary + offset):
        for income in (start, start + 1):
            younger = {
                "age": 60,
                "esa_income_reported": report,
                "private_pension_income": income,
            }
            units.append(([younger, older], 0))
    sim = families(year, units)
    pc = sim.calculate("pension_credit", year)
    esa = sim.calculate("esa_income", year)
    assert pc[0] == pytest.approx(guarantee - math.floor(guarantee), abs=0.01)
    assert pc[1] == 0
    total = pc + esa
    assert (total[1::2] <= total[::2]).all()


@settings(derandomize=True, max_examples=6, deadline=None)
@given(
    age=st.integers(25, 60),
    income=st.integers(0, 50_000),
    report=st.integers(1, 8_000),
    capital=st.integers(0, 17_000),
)
@example(age=25, income=0, report=3_000, capital=0)
def test_working_age_awards_keep_the_report_less_tariff(age, income, report, capital):
    claimant = {
        "age": age,
        "is_claimant_or_partner": True,
        "esa_income_reported": report,
        "private_pension_income": income,
    }
    partner = {"age": 60, "is_claimant_or_partner": True}
    sim = families(2025, [([claimant], capital), ([claimant, partner], capital)])
    assert sim.calculate("is_couple", 2025).tolist() == [False, True]
    # With no work or UC claim, the working-age rule deducts only tariff
    # income (ESA Regs 2008 reg 118) and excludes capital over £16,000.
    tariff = math.ceil(max(0, capital - 6_000) / 250) * 52
    expected = max(0, report - tariff) if capital <= 16_000 else 0
    assert not sim.calculate("is_SP_age", 2025).any()
    assert sim.calculate("esa_income", 2025).tolist() == [expected, expected]


def test_esa_tax_respects_the_nearest_pension_override():
    claimant = {
        "age": 60,
        "esa_income_reported": 1_909.20,
        "self_employment_income": 520,
    }
    partner = {"age": 68, "state_pension": 0}
    sim = families(2025, [([claimant, partner], 0)])
    sim.set_input("is_married", 2025, [False])
    parent = sim.get_branch("means_test_adjusted_inputs")
    parent.set_input("private_pension_income", 2025, [0, 0])
    child = parent.get_branch("low")
    child.set_input("private_pension_income", 2025, [17_000, 0])
    # ESA Regs Sch 7 para 5 and Sch 8 para 1. Disregard the £520 profit.
    # Tax on the pension is (£17,000 - £12,570) × 20% = £886.
    # £18,023.20 - £17,000 + £886 = £1,909.20.
    assert child.calculate("esa_income", 2025)[0] == pytest.approx(1_909.20, abs=0.01)
    assert child.calculate("pension_credit_income_tax_without_earnings", 2025)[
        0
    ] == pytest.approx(886, abs=0.01)


def test_partner_earnings_disregard_from_esa_commencement():
    # ESA Regs 2008 reg 1(a) and Sch 7 paras 6 and 7 as made.
    sim = families(2025, [([{"age": 60}, {"age": 68}], 0)])
    esa = sim.tax_benefit_system.parameters.gov.dwp.ESA.income
    assert esa.income_disregard_couple("2008-10-26") is None
    assert esa.income_disregard_couple("2008-10-27") == 20
