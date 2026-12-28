"""Corporation tax feedback from deductible costs.

Firm profits are supplied net of costs. With
``gov.contrib.policyengine.firm_feedback.corporation_tax`` on, a reform's
change in a firm's deductible modelled costs (``firm_deductible_cost_change``)
comes off its taxable profit, and corporation tax is worked out again. The
switch is off by default, and then nothing changes.

The hand cases raise the 2026-27 standard business rates multiplier in
England from 0.48 to 0.58, so a firm with a rateable value of 100,000 pays
10,000 more rates. Corporation tax 2026-27: 19% up to 50,000, 25% from
250,000, marginal relief of 3/200 of the gap between the upper limit and the
profits in between.
"""

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

YEAR = 2026
ALWAYS = "2020-01-01.2035-12-31"
SWITCH = "gov.contrib.policyengine.firm_feedback.corporation_tax"
RATES = {"gov.hmrc.business_rates.multipliers.standard": {ALWAYS: 0.58}}
ON = {SWITCH: {ALWAYS: True}}


def firm(profit, **inputs):
    return {
        "firm_region": {YEAR: "NORTH_WEST"},
        "firm_rateable_value": {YEAR: 100_000},
        "firm_taxable_trading_profit": {YEAR: profit},
        **{name: {YEAR: value} for name, value in inputs.items()},
    }


def simulation(firms, reform=None):
    return Simulation(
        situation={"firms": {f"firm_{i}": f for i, f in enumerate(firms)}},
        reform=reform,
    )


def values(sim, variable):
    return np.asarray(sim.calculate(variable, YEAR), dtype=float)


PROFITS = [40_000, 150_000, 1_000_000, 5_000]


def test_the_switch_is_off_by_default():
    system = CountryTaxBenefitSystem()
    assert not system.parameters(
        YEAR
    ).gov.contrib.policyengine.firm_feedback.corporation_tax


@pytest.mark.parametrize(
    "reform",
    [
        RATES,
        {"gov.hmrc.national_insurance.class_1.employer_scale[1].rate": {ALWAYS: 0.2}},
        {"gov.contrib.policyengine.employer_ni.employee_incidence": {ALWAYS: 0}},
    ],
    ids=["business_rates", "employer_ni_rate", "employer_ni_incidence"],
)
def test_with_the_switch_off_corporation_tax_does_not_move(reform):
    firms = [
        firm(profit, firm_paybill=500_000, firm_employees=20) for profit in PROFITS
    ]
    sim = simulation(firms, reform)
    assert values(sim, "firm_deductible_cost_change").tolist() == [0] * len(PROFITS)
    for variable in ("firm_profits_before_patent_box", "corporation_tax"):
        assert values(sim, variable).tolist() == values(sim.baseline, variable).tolist()


def test_the_baseline_has_no_change_even_with_the_switch_on():
    sim = simulation([firm(p) for p in PROFITS], ON)
    assert values(sim, "firm_deductible_cost_change").tolist() == [0] * len(PROFITS)
    assert values(sim.baseline, "firm_deductible_cost_change").tolist() == [0] * len(
        PROFITS
    )
    assert (
        values(sim, "corporation_tax").tolist()
        == values(sim.baseline, "corporation_tax").tolist()
    )


def test_hand_cases_at_19_percent_marginal_25_percent_and_a_loss():
    sim = simulation([firm(p) for p in PROFITS], {**RATES, **ON})
    assert values(sim, "firm_business_rates") - values(
        sim.baseline, "firm_business_rates"
    ) == pytest.approx([10_000] * 4, abs=0.1)
    assert values(sim, "firm_deductible_cost_change") == pytest.approx(
        [10_000] * 4, abs=0.1
    )
    # 40,000 -> 30,000 at 19%: 7,600 -> 5,700.
    # 150,000 -> 140,000 in the marginal band: 37,500 - 1,500 = 36,000 ->
    # 35,000 - 1,650 = 33,350.
    # 1,000,000 -> 990,000 at 25%: 250,000 -> 247,500.
    # 5,000 -> a loss of 5,000: 950 -> 0.
    assert values(sim.baseline, "corporation_tax") == pytest.approx(
        [7_600, 36_000, 250_000, 950], abs=0.1
    )
    assert values(sim, "corporation_tax") == pytest.approx(
        [5_700, 33_350, 247_500, 0], abs=0.1
    )


def test_ring_fence_reliefs_against_other_profits_follow_the_lower_profits():
    """Other profits fall from 1,000,000 to 990,000, taxed at 25%."""
    firms = [
        # This year's loss claimed: 990,000 - 600,000 = 390,000.
        firm(
            1_000_000,
            firm_ring_fence_profits=-600_000,
            firm_claims_ring_fence_loss_against_other_profits=True,
        ),
        # The loss covers all other profits. 510,000 rather than 500,000 is
        # left for the supplement's pool.
        firm(
            1_000_000,
            firm_ring_fence_profits=-1_500_000,
            firm_claims_ring_fence_loss_against_other_profits=True,
            firm_claims_ring_fence_expenditure_supplement=True,
        ),
        # Not claimed: group relief is limited to 990,000 - 600,000, so
        # 600,000 stays taxable.
        firm(
            1_000_000,
            firm_ring_fence_profits=-600_000,
            firm_group_relief_claimed=1_000_000,
        ),
        # Losses brought forward, no deductions allowance: 50% of 990,000.
        firm(
            1_000_000,
            firm_ring_fence_losses_brought_forward=10_000_000,
            firm_ring_fence_losses_claimed_against_other_profits=10_000_000,
            firm_deductions_allowance_share=0,
        ),
    ]
    sim = simulation(firms, {**RATES, **ON})
    assert values(sim.baseline, "corporation_tax") == pytest.approx(
        [100_000, 0, 150_000, 125_000], abs=0.5
    )
    assert values(sim, "corporation_tax") == pytest.approx(
        [97_500, 0, 150_000, 123_750], abs=0.5
    )
    supplement = "firm_ring_fence_expenditure_supplement"
    assert values(sim.baseline, supplement) == pytest.approx([0, 50_000, 0, 0])
    assert values(sim, supplement) == pytest.approx([0, 51_000, 0, 0])


def test_half_the_change_falls_on_capital():
    reform = {
        **RATES,
        **ON,
        "gov.contrib.policyengine.firm_incidence.capital": {ALWAYS: 0.5},
    }
    sim = simulation([firm(1_000_000)], reform)
    # 1,000,000 - 0.5 x 10,000 = 995,000 at 25%.
    assert values(sim, "corporation_tax") == pytest.approx([248_750], abs=0.1)


def test_employer_ni_falls_on_profit_only_through_its_capital_share():
    reform = {
        **ON,
        "gov.hmrc.national_insurance.class_1.employer_scale[1].rate": {ALWAYS: 0.25},
    }
    inputs = dict(firm_paybill=1_000_000, firm_employees=20)
    at_defaults = simulation([firm(1_000_000, **inputs)], reform)
    # Employee incidence 1 puts the whole change on pay.
    assert values(at_defaults, "firm_deductible_cost_change").tolist() == [0]
    shared = simulation(
        [firm(1_000_000, **inputs)],
        {
            **reform,
            "gov.contrib.policyengine.employer_ni.employee_incidence": {ALWAYS: 0},
        },
    )
    ni_change = values(shared, "firm_deductible_employer_ni") - values(
        shared.baseline, "firm_deductible_employer_ni"
    )
    assert ni_change[0] > 0
    # (1 - 0) x 0.5 of the change falls on profit.
    assert values(shared, "firm_deductible_cost_change") == pytest.approx(
        0.5 * ni_change, abs=0.1
    )
    assert values(shared.baseline, "corporation_tax") - values(
        shared, "corporation_tax"
    ) == pytest.approx(0.25 * 0.5 * ni_change, abs=0.1)


def test_no_term_is_counted_twice():
    system = CountryTaxBenefitSystem()
    variables = system.variables

    def leaves(name):
        variable = variables[name]
        adds = list(variable.adds or []) if isinstance(variable.adds, list) else []
        if not adds:
            return [name]
        return [leaf for term in adds for leaf in leaves(term)]

    costs = leaves("firm_deductible_costs")
    employer_ni = leaves("firm_deductible_employer_ni")
    assert len(costs) == len(set(costs))
    assert len(employer_ni) == len(set(employer_ni))
    # Employer NI is counted before the Employment Allowance, which is taken
    # off the other costs, so a change in the allowance falls on capital.
    assert set(costs) & set(employer_ni) == set()
    assert variables["firm_deductible_costs"].subtracts == ["employment_allowance"]
    not_deductible = {
        "corporation_tax",
        "bank_surcharge",
        "supplementary_charge",
        "residential_property_developer_tax",
        "energy_profits_levy",
        "bank_levy",
        "electricity_generator_levy",
        "diverted_profits_tax",
        "unassessed_transfer_pricing_profits_charge",
        "firm_domestic_top_up_tax",
        "firm_multinational_top_up_tax",
        "firm_economic_crime_levy",
        "firm_annual_tax_on_enveloped_dwellings",
        "firm_property_transaction_tax",
        "firm_stamp_tax_on_shares",
        "firm_stamp_tax_on_shares_higher_rate",
        "firm_stamp_duty_on_bearer_instruments",
        "firm_vat",
        "firm_protective_award_cost",
        "firm_penalties_and_awards",
        "firm_alcohol_duty",
        "firm_tobacco_duty",
        "firm_gambling_duty",
    }
    assert not_deductible & (set(costs) | set(employer_ni)) == set()
