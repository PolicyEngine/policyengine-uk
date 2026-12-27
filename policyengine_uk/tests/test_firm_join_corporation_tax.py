"""A firm that uses rules from both firm lines.

The corporation tax reliefs, credits and other charges (#3197) were built on
a3563d353, apart from the taxes the main firm line added after it (#3191 to
#3202). Joined, a firm that uses rules from both lines must pay the sum of the
two: each line's terms are in ``firm_tax`` and ``firm_only_tax`` once, and
neither line's inputs move the other's taxes.

With the corporation tax feedback on
(``gov.contrib.policyengine.firm_feedback.corporation_tax``), a rise in a
main-line deductible cost must reach the #3197 reliefs through the profits
they read: community investment tax relief still comes off the lower tax, and a
loss the cost rise creates is carried back for a repayment.

Corporation tax 2025-26 and 2026-27: 19% up to 50,000, 25% from 250,000,
marginal relief of 3/200 of the gap between 250,000 and the profits in
between.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

YEARS = (2026, 2027)
ALWAYS = "2020-01-01.2035-12-31"

BASE = {
    "firm_legal_form": "COMPANY",
    "firm_taxable_trading_profit": 1_000_000.0,
}

# Inputs for taxes the main line added after a3563d353.
MAIN_LINE_INPUTS = {
    "firm_aml_regulated_share": 1.0,
    "firm_economic_crime_levy_uk_revenue": 40_000_000.0,
    "firm_skills_charge_certificates": 2.0,
    "firm_skills_charge_further_six_month_periods": 3.0,
    "firm_customs_duty_at_standard_rates": 1_000.0,
    "firm_customs_duty_at_other_rates": 300.0,
    **{
        f"firm_hgv_levy_vehicles_{band}_{euro}": 2.0
        for band in ("band_a", "band_b", "band_c")
        for euro in ("euro_6", "not_euro_6")
    },
}
MAIN_LINE_TAXES = (
    "firm_economic_crime_levy",
    "firm_immigration_skills_charge",
    "firm_customs_duty",
    "firm_hgv_road_user_levy",
)

# Inputs for the #3197 rules: three that change corporation tax (land
# remediation, community investment and double taxation relief), the other
# charges, and a repayment.
CORPORATION_TAX_INPUTS = {
    "firm_land_remediation_expenditure": 100_000.0,
    "firm_community_investment": 1_000_000.0,
    "firm_double_taxation_relief_income": 100_000.0,
    "firm_double_taxation_relief_foreign_tax": 10_000.0,
    "firm_loans_to_participators": 100_000.0,
    "firm_benefits_to_participators": 10_000.0,
    "firm_unauthorised_payments_received": 10_000.0,
    "firm_ring_fence_decommissioning_carry_back_repayment": 5_000.0,
}
CORPORATION_TAX_TERMS = (
    "firm_corporation_tax_other_charges",
    "firm_other_hmrc_charges",
)
CORPORATION_TAX_CREDITS = ("firm_ring_fence_decommissioning_repayment",)

FIRMS = {
    "neither": BASE,
    "main_line": {**BASE, **MAIN_LINE_INPUTS},
    "corporation_tax": {**BASE, **CORPORATION_TAX_INPUTS},
    "both": {**BASE, **MAIN_LINE_INPUTS, **CORPORATION_TAX_INPUTS},
}


def _situation(firms, years):
    return {
        "firms": {
            name: {
                variable: {year: value for year in years}
                for variable, value in inputs.items()
            }
            for name, inputs in firms.items()
        }
    }


@pytest.fixture(scope="module")
def simulation():
    return Simulation(situation=_situation(FIRMS, YEARS))


def _values(sim, variable, year):
    return dict(zip(FIRMS, np.asarray(sim.calculate(variable, year), dtype=float)))


@pytest.mark.parametrize("year", YEARS)
def test_each_line_pays_its_own_taxes(simulation, year):
    for tax in MAIN_LINE_TAXES:
        paid = _values(simulation, tax, year)
        assert paid["main_line"] > 0 and paid["both"] == pytest.approx(
            paid["main_line"]
        )
        assert paid["neither"] == 0 and paid["corporation_tax"] == 0
    for term in CORPORATION_TAX_TERMS + CORPORATION_TAX_CREDITS:
        paid = _values(simulation, term, year)
        assert paid["corporation_tax"] > 0
        assert paid["both"] == pytest.approx(paid["corporation_tax"])
        assert paid["neither"] == 0 and paid["main_line"] == 0
    for relief in (
        "firm_land_remediation_additional_deduction",
        "firm_community_investment_tax_relief",
        "firm_double_taxation_relief",
    ):
        given = _values(simulation, relief, year)
        assert given["corporation_tax"] > 0
        assert given["both"] == pytest.approx(given["corporation_tax"])
        assert given["main_line"] == 0


@pytest.mark.parametrize("year", YEARS)
def test_main_line_inputs_leave_corporation_tax_alone(simulation, year):
    tax = _values(simulation, "corporation_tax", year)
    assert tax["main_line"] == pytest.approx(tax["neither"])
    assert tax["both"] == pytest.approx(tax["corporation_tax"])
    assert tax["corporation_tax"] < tax["neither"]


@pytest.mark.parametrize("total", ["firm_tax", "firm_only_tax"])
@pytest.mark.parametrize("year", YEARS)
def test_a_firm_using_both_lines_pays_the_sum_of_the_two(simulation, total, year):
    paid = _values(simulation, total, year)
    main_line = paid["main_line"] - paid["neither"]
    corporation_tax = paid["corporation_tax"] - paid["neither"]
    assert paid["both"] - paid["neither"] == pytest.approx(main_line + corporation_tax)
    # Each line adds exactly its own terms, once.
    taxes = {t: _values(simulation, t, year) for t in MAIN_LINE_TAXES}
    assert main_line == pytest.approx(sum(t["main_line"] for t in taxes.values()))
    tax = _values(simulation, "corporation_tax", year)
    terms = sum(
        _values(simulation, t, year)["corporation_tax"] for t in CORPORATION_TAX_TERMS
    )
    credits = sum(
        _values(simulation, t, year)["corporation_tax"] for t in CORPORATION_TAX_CREDITS
    )
    assert corporation_tax == pytest.approx(
        tax["corporation_tax"] - tax["neither"] + terms - credits
    )


# Feedback: the 2026-27 standard multiplier in England rises from 0.48 to
# 0.58, so a firm with a rateable value of 100,000 pays 10,000 more rates,
# and with the switch on its profits fall by 10,000.
FEEDBACK_YEAR = 2026
FEEDBACK_REFORM = {
    "gov.hmrc.business_rates.multipliers.standard": {ALWAYS: 0.58},
    "gov.contrib.policyengine.firm_feedback.corporation_tax": {ALWAYS: True},
}
RATED = {"firm_region": "NORTH_WEST", "firm_rateable_value": 100_000.0}
FEEDBACK_FIRMS = {
    # Profits 1,000,000 less the 50,000 land remediation additional
    # deduction: 950,000. Tax 25% = 237,500, less community investment tax
    # relief of 5% x 1,000,000 = 50,000: 187,500. With the feedback, profits
    # 940,000, tax 235,000 - 50,000 = 185,000.
    "reliefs": {
        **BASE,
        **RATED,
        "firm_land_remediation_expenditure": 100_000.0,
        "firm_community_investment": 1_000_000.0,
    },
    # Profit 5,000: tax 19% = 950. With the feedback a loss of 5,000, all
    # carried back against 100,000 of last year's profits: tax at 2025-26
    # rates on 100,000 is 25,000 - 3/200 x 150,000 = 22,750, and on 95,000
    # is 23,750 - 3/200 x 155,000 = 21,425, so 1,325 is repaid.
    "carry_back": {
        **BASE,
        **RATED,
        "firm_taxable_trading_profit": 5_000.0,
        "firm_carry_back_profits_available": 100_000.0,
    },
}


@pytest.fixture(scope="module")
def feedback():
    situation = _situation(FEEDBACK_FIRMS, (FEEDBACK_YEAR,))
    return (
        Simulation(situation=situation),
        Simulation(situation=situation, reform=FEEDBACK_REFORM),
    )


def _change(feedback, variable):
    baseline, reform = feedback
    return np.asarray(
        reform.calculate(variable, FEEDBACK_YEAR), dtype=float
    ) - np.asarray(baseline.calculate(variable, FEEDBACK_YEAR), dtype=float)


def test_the_feedback_reaches_the_corporation_tax_reliefs(feedback):
    baseline, reform = feedback
    np.testing.assert_allclose(
        _change(feedback, "firm_business_rates"), [10_000, 10_000]
    )
    np.testing.assert_allclose(
        baseline.calculate("corporation_tax", FEEDBACK_YEAR), [187_500, 950]
    )
    np.testing.assert_allclose(
        reform.calculate("corporation_tax", FEEDBACK_YEAR), [185_000, 0]
    )
    np.testing.assert_allclose(
        reform.calculate("firm_community_investment_tax_relief", FEEDBACK_YEAR),
        [50_000, 0],
    )
    np.testing.assert_allclose(
        reform.calculate("firm_trading_loss_carried_back", FEEDBACK_YEAR), [0, 5_000]
    )
    np.testing.assert_allclose(
        baseline.calculate("firm_trading_loss_carry_back_repayment", FEEDBACK_YEAR),
        [0, 0],
    )
    np.testing.assert_allclose(
        reform.calculate("firm_trading_loss_carry_back_repayment", FEEDBACK_YEAR),
        [0, 1_325],
    )


@pytest.mark.parametrize("total", ["firm_tax", "firm_only_tax"])
def test_the_totals_count_the_feedback_and_the_repayment_once(feedback, total):
    # reliefs: rates +10,000, corporation tax 187,500 -> 185,000 (-2,500):
    #   +7,500.
    # carry_back: rates +10,000, corporation tax 950 -> 0 (-950), repayment
    #   +1,325 subtracted: 10,000 - 950 - 1,325 = 7,725.
    np.testing.assert_allclose(_change(feedback, total), [7_500, 7_725])


def _pair(firms, reform):
    situation = _situation(firms, (FEEDBACK_YEAR,))
    return (
        Simulation(situation=situation),
        Simulation(situation=situation, reform=reform),
    )


def test_the_feedback_scales_with_the_capital_share():
    # With half of a firm-only cost change on capital, profits fall by
    # 5,000. reliefs: profits 945,000, tax 25% = 236,250 - 50,000 =
    # 186,250. carry_back: profit 5,000 - 5,000 = 0, so no loss to carry
    # back and no repayment.
    pair = _pair(
        FEEDBACK_FIRMS,
        {
            **FEEDBACK_REFORM,
            "gov.contrib.policyengine.firm_incidence.capital": {ALWAYS: 0.5},
        },
    )
    np.testing.assert_allclose(
        _change(pair, "firm_deductible_cost_change"), [5_000, 5_000]
    )
    np.testing.assert_allclose(
        pair[1].calculate("corporation_tax", FEEDBACK_YEAR), [186_250, 0]
    )
    np.testing.assert_allclose(
        pair[1].calculate("firm_trading_loss_carry_back_repayment", FEEDBACK_YEAR),
        [0, 0],
    )


def test_the_new_charges_are_not_deductible_costs():
    # The unauthorised payments charge on 10,000 received rises from 40% to
    # 50%: firm_other_hmrc_charges +1,000. It is not a deductible cost, so
    # with the feedback on profits and corporation tax (25% x 1,000,000 =
    # 250,000) do not move, and both totals rise by 1,000.
    pair = _pair(
        {"charged": {**BASE, "firm_unauthorised_payments_received": 10_000.0}},
        {
            "gov.hmrc.corporation_tax.other_charges.pension_charges."
            "unauthorised_payments_rate": {ALWAYS: 0.5},
            "gov.contrib.policyengine.firm_feedback.corporation_tax": {ALWAYS: True},
        },
    )
    np.testing.assert_allclose(_change(pair, "firm_other_hmrc_charges"), [1_000])
    np.testing.assert_allclose(_change(pair, "firm_deductible_cost_change"), [0])
    np.testing.assert_allclose(
        pair[1].calculate("corporation_tax", FEEDBACK_YEAR), [250_000]
    )
    for total in ("firm_tax", "firm_only_tax"):
        np.testing.assert_allclose(_change(pair, total), [1_000])


def test_a_savings_basic_rate_reform_moves_the_policyholders_rate_tax():
    # From 2027-28 the policyholders' rate is the savings basic rate (Finance
    # Act 2012 s.102 as amended by Finance Act 2026). The model's 2027-28
    # savings basic rate is 24% (22% enacted plus Budget 2026's 2 points):
    # 24% x 1,000,000 = 240,000. At 25%, 250,000, so both totals rise by
    # 10,000. No household variable holds a life company's policyholder
    # profits, so the change is counted once.
    year = 2027
    situation = _situation(
        {
            "life": {
                **BASE,
                "firm_policyholders_share_of_i_minus_e_profit": 1_000_000.0,
            }
        },
        (year,),
    )
    baseline = Simulation(situation=situation)
    reform = Simulation(
        situation=situation,
        reform={"gov.hmrc.income_tax.rates.savings.basic": {ALWAYS: 0.25}},
    )
    np.testing.assert_allclose(
        baseline.calculate("firm_policyholders_rate_tax", year), [240_000]
    )
    np.testing.assert_allclose(
        reform.calculate("firm_policyholders_rate_tax", year), [250_000]
    )
    for total in ("firm_tax", "firm_only_tax"):
        change = np.asarray(reform.calculate(total, year)) - np.asarray(
            baseline.calculate(total, year)
        )
        np.testing.assert_allclose(change, [10_000])


TONNAGE_FIRM = {
    **BASE,
    **RATED,
    "firm_taxable_trading_profit": 0.0,
    "firm_carry_back_profits_available": 100_000.0,
    "firm_tonnage_tax_operated_hundred_ton_days_band_1": 3_650.0,
    "firm_tonnage_tax_operated_hundred_ton_days_band_2": 32_850.0,
    "firm_tonnage_tax_operated_hundred_ton_days_band_3": 54_750.0,
    "firm_tonnage_tax_operated_hundred_ton_days_band_4": 18_250.0,
}


@pytest.mark.parametrize(
    "ordinary_share, loss, repayment, total_change",
    [
        # The cost belongs to the tonnage activities: in law it gives no
        # relief, so there is no loss, no repayment, and the totals rise by
        # the full 10,000.
        (0.0, 0, 0, 10_000),
        # Half of it to the ordinary trade: a 5,000 loss carried back
        # against 100,000 of 2025-26 profits: 22,750 less the tax on 95,000,
        # 23,750 - 3/200 x 155,000 = 21,425, so 1,325 is repaid.
        (0.5, -5_000, 1_325, 8_675),
        # The default of 1 puts all of it on the ordinary trade: a 10,000
        # loss, 22,750 less the tax on 90,000, 22,500 - 3/200 x 160,000 =
        # 20,100, so 2,650 is repaid. Supply the share for such a firm.
        (None, -10_000, 2_650, 7_350),
    ],
)
def test_a_tonnage_tax_firm_gets_feedback_only_on_its_ordinary_trade_share(
    ordinary_share, loss, repayment, total_change
):
    """With the feedback on, only firm_deductible_costs_ordinary_trade_share
    of a cost change comes off ordinary profits. Corporation tax on the
    tonnage profits does not move."""
    # Tonnage tax profits 36,135 (as in corporation_tax_family_wiring.yaml):
    # 19% = 6,865.65 in both simulations.
    firm = dict(TONNAGE_FIRM)
    if ordinary_share is not None:
        firm["firm_deductible_costs_ordinary_trade_share"] = ordinary_share
    baseline, reform = _pair({"tonnage": firm}, FEEDBACK_REFORM)
    for sim in (baseline, reform):
        np.testing.assert_allclose(
            sim.calculate("corporation_tax", FEEDBACK_YEAR), [6_865.65], atol=0.01
        )
    np.testing.assert_allclose(
        reform.calculate("firm_profits_before_losses", FEEDBACK_YEAR), [loss]
    )
    np.testing.assert_allclose(
        reform.calculate("firm_trading_loss_carry_back_repayment", FEEDBACK_YEAR),
        [repayment],
    )
    for total in ("firm_tax", "firm_only_tax"):
        np.testing.assert_allclose(_change((baseline, reform), total), [total_change])
