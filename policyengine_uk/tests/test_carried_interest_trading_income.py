"""Carried interest as trading income from 2026-27 (ITTOIA 2005 s. 23I).

From 6 April 2026, 72.5% of qualifying carried interest is the profits of a
trade, charged to Income Tax and Class 4 National Insurance. Before that it
is a chargeable gain, at a flat 32% in 2025-26. The amounts are worked out by
hand.
"""

import warnings

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data.capital_gains_projection import (
    CapitalGainsProjection,
    UnprojectedCarriedInterestWarning,
)
from policyengine_uk.utils.household_subset import household_subset

SHARE = "gov.hmrc.income_tax.carried_interest.taxable_share"
STATIC = {"gov.simulation.capital_gains_responses.elasticity": {"2026": 0}}
TAXES = ("income_tax", "ni_class_4", "capital_gains_tax")


def simulate(year, people, region="LONDON", benunits=None, reform=None):
    names = [f"person_{i}" for i in range(len(people))]
    return Simulation(
        situation={
            "people": {
                name: {
                    "age": {year: 45},
                    **{key: {year: value} for key, value in person.items()},
                }
                for name, person in zip(names, people)
            },
            "benunits": {
                f"benunit_{i}": {"members": members}
                for i, members in enumerate(benunits or [[name] for name in names])
            },
            "households": {"household": {"members": names, "region": {year: region}}},
        },
        reform=reform,
    )


def manager(wages, carried, other_gains=0, **others):
    return {
        "employment_income": wages,
        "capital_gains_before_response": carried + other_gains,
        "capital_gains_carried_interest": carried,
        **others,
    }


def taxes(simulation, year):
    return {name: np.array(simulation.calculate(name, year)) for name in TAXES}


@pytest.mark.parametrize("region", ["LONDON", "WALES", "NORTHERN_IRELAND"])
def test_carried_interest_bears_income_tax_and_class_4_in_2026_27(region):
    people = [
        # £72,500 at 45%. Class 4 is held to 2% by regulation 100, since
        # Class 1 on the wages passes the maximum: £37,700 x 2% + £22,230 x 2%.
        manager(200_000, 100_000),
        # £14,500 at 20%, and (£14,500 - £12,570) x 6%.
        manager(30_000, 20_000),
        manager(30_000, 0),
        manager(200_000, 0),
    ]
    result = taxes(simulate(2026, people, region), 2026)
    np.testing.assert_allclose(result["capital_gains_tax"], 0)
    income_tax = result["income_tax"]
    assert income_tax[0] - income_tax[3] == pytest.approx(32_625, abs=0.05)
    assert income_tax[1] - income_tax[2] == pytest.approx(2_900, abs=0.05)
    np.testing.assert_allclose(result["ni_class_4"], [1_198.6, 115.8, 0, 0], atol=0.02)


def test_scottish_rates_apply():
    people = [manager(200_000, 100_000), manager(200_000, 0)]
    income_tax = simulate(2026, people, "SCOTLAND").calculate("income_tax", 2026)
    # The Scottish top rate is 48%.
    assert income_tax[0] - income_tax[1] == pytest.approx(34_800, abs=0.05)


@pytest.mark.parametrize("year, tax", [(2015, 0.28), (2024, 0.28), (2025, 0.32)])
def test_it_is_a_capital_gain_before_2026_27(year, tax):
    exempt = {2015: 11_100, 2024: 3_000, 2025: 3_000}[year]
    people = [manager(200_000, 100_000), manager(200_000, 0)]
    result = taxes(simulate(year, people), year)
    assert result["capital_gains_tax"][0] == pytest.approx((100_000 - exempt) * tax)
    assert result["income_tax"][0] == result["income_tax"][1]
    assert result["ni_class_4"][0] == 0


def test_other_gains_keep_the_exempt_amount_and_lose_the_band():
    people = [
        # Taxable income is £37,430 + £29,000 of profits, over the £37,700
        # limit, so the £10,000 - £3,000 of other gains bears 24%.
        manager(50_000, 40_000, 10_000),
        # Without carried interest, £270 of band is left at 18%.
        manager(50_000, 0, 10_000),
        # Relief gains: £17,000 at 18%.
        manager(50_000, 40_000, 20_000, capital_gains_badr=20_000),
    ]
    result = taxes(simulate(2026, people), 2026)
    np.testing.assert_allclose(
        result["capital_gains_tax"],
        [1_680, 270 * 0.18 + 6_730 * 0.24, 3_060],
        atol=0.02,
    )


def test_it_tapers_the_allowance_of_the_person_who_receives_it():
    # £90,000 + £36,250 is over £125,140, so no Personal Allowance is left.
    # Taxable income of £126,250 bears £7,540 + £34,976 + £1,110 x 45%.
    # The partner and the second family pay as they would without it.
    people = [manager(90_000, 50_000), manager(30_000, 0), manager(30_000, 0)]
    simulation = simulate(
        2026, people, benunits=[["person_0", "person_1"], ["person_2"]]
    )
    np.testing.assert_allclose(
        simulation.calculate("income_tax", 2026),
        [7_540 + 34_976 + 499.5, 3_486, 3_486],
        atol=0.05,
    )


def test_amounts_that_are_not_carried_interest_gains():
    people = [
        # ITTOIA s.23I counts positive receipts independently of gains.
        {"employment_income": 30_000, "capital_gains_carried_interest": 20_000},
        manager(30_000, -5_000),
        # An unrelated capital loss cannot reduce the receipt.
        {
            "employment_income": 30_000,
            "capital_gains_before_response": 10_000,
            "capital_gains_carried_interest": 20_000,
        },
    ]
    profits = simulate(2026, people).calculate("carried_interest_profits", 2026)
    # £20,000 x 72.5% in both positive cases.
    np.testing.assert_allclose(profits, [14_500, 0, 14_500], atol=0.01, rtol=0)


def test_investors_relief_gains_come_before_carried_interest():
    """Only gains left after excluding the receipt can get Investors' Relief."""
    relief = {"capital_gains_investors_relief": 60_000}
    people = [
        # Parts that fit: £57,000 at 18%, and 72.5% x £100,000 at 45%.
        manager(200_000, 100_000, 60_000, **relief),
        # TCGA s.103KA leaves no gain. ITTOIA s.23I still gives £72,500 at 45%.
        manager(200_000, 100_000, 0, **relief),
        manager(200_000, 0),
    ]
    result = taxes(simulate(2026, people), 2026)
    np.testing.assert_allclose(result["capital_gains_tax"], [10_260, 0, 0], atol=0.01)
    income_tax = result["income_tax"]
    assert income_tax[0] - income_tax[2] == pytest.approx(32_625, abs=0.05)
    assert income_tax[1] - income_tax[2] == pytest.approx(32_625, abs=0.01)


def test_a_reform_to_the_share():
    people = [manager(200_000, 100_000)]
    # Count it in full, as for non-qualifying carried interest.
    in_full = simulate(2026, people, reform={SHARE: {"2026": 1}, **STATIC})
    assert in_full.calculate("carried_interest_profits", 2026)[0] == 100_000
    # At zero it is a capital gain again: £97,000 x 32%.
    as_gain = simulate(2026, people, reform={SHARE: {"2026": 0}, **STATIC})
    assert as_gain.calculate("capital_gains_tax", 2026)[0] == pytest.approx(31_040)
    assert as_gain.calculate("carried_interest_profits", 2026)[0] == 0


def test_moving_it_between_taxes_is_no_new_tax_on_gains():
    # At the default elasticity the gains stay as they are: £97,000 x 32%, and
    # for someone with other gains £50,000 x 24% + £97,000 x 32%.
    people = [manager(200_000, 100_000), manager(200_000, 100_000, 50_000)]
    changed = simulate(2026, people, reform={SHARE: {"2026": 0}})
    np.testing.assert_allclose(
        changed.calculate("capital_gains_behavioural_response", 2026), 0
    )
    # The exempt amount goes to the gains taxed most: £97,000 x 32% + £12,000.
    np.testing.assert_allclose(
        changed.calculate("capital_gains_tax", 2026), [31_040, 43_040], atol=0.05
    )


def test_earlier_trading_losses_do_not_reduce_its_class_4():
    def class_4(profit, own_loss=0):
        person = {
            "age": {2025: 45, 2026: 45},
            "trading_loss": {2025: 30_000, 2026: own_loss},
            "self_employment_income": {2025: 0, 2026: profit},
            "capital_gains_before_response": {2025: 0, 2026: 40_000},
            "capital_gains_carried_interest": {2025: 0, 2026: 40_000},
        }
        simulation = Simulation(
            situation={
                "people": {"person": person},
                "benunits": {"benunit": {"members": ["person"]}},
                "households": {"household": {"members": ["person"]}},
            }
        )
        names = ("ni_class_4", "ni_class_4_losses_carried_forward")
        return [simulation.calculate(name, 2026)[0] for name in names]

    # (£29,000 - £12,570) x 6%, and the loss waits for the trade that made it.
    assert class_4(0) == pytest.approx([985.8, 30_000], abs=0.02)
    # That trade's £10,000 uses £10,000 of it.
    assert class_4(10_000) == pytest.approx([985.8, 20_000], abs=0.02)
    # This year's loss is set against all income: (£29,000 - £5,000 - £12,570).
    assert class_4(0, own_loss=5_000) == pytest.approx([685.8, 30_000], abs=0.02)


def test_a_loss_set_against_wages_reduces_its_class_4_later():
    """SSCBA 1992 Sch. 2 para. 3(4)(b): "any relevant trade"."""

    def class_4(wages_2025, supplied=None, profit=0, loss=30_000):
        person = {
            "age": {2025: 45, 2026: 45, 2027: 45},
            "employment_income": {2025: wages_2025, 2026: 0, 2027: 0},
            "self_employment_income": {2025: profit, 2026: 0, 2027: 0},
            "trading_loss": {2025: loss, 2026: 0, 2027: 0},
            "capital_gains_before_response": {2025: 0, 2026: 40_000, 2027: 40_000},
            "capital_gains_carried_interest": {2025: 0, 2026: 40_000, 2027: 40_000},
        }
        if supplied is not None:
            person["ni_class_4_losses_brought_forward"] = {2026: supplied}
        simulation = Simulation(
            situation={
                "people": {"person": person},
                "benunits": {"benunit": {"members": ["person"]}},
                "households": {"household": {"members": ["person"]}},
            }
        )
        return [
            simulation.calculate(name, year)[0]
            for year in (2026, 2027)
            for name in ("ni_class_4_loss_relief", "ni_class_4_losses_carried_forward")
        ]

    # All £30,000 was set against wages: £29,000 of profits, then £1,000.
    assert class_4(60_000) == pytest.approx([29_000, 1_000, 1_000, 0], abs=0.01)
    # Wages of £12,000 took £12,000. The other £18,000 waits for its trade.
    assert class_4(12_000) == pytest.approx([12_000, 18_000, 0, 18_000], abs=0.01)
    # An entered balance counts as it is: £5,000, although £30,000 was set
    # against wages. The history shows that all of it can reduce any trade.
    assert class_4(60_000, 5_000) == pytest.approx([5_000, 0, 0, 0], abs=0.01)
    assert class_4(50_000, 30_000) == pytest.approx([29_000, 1_000, 1_000, 0], abs=0.01)
    assert class_4(0, 30_000) == pytest.approx([0, 30_000, 0, 30_000], abs=0.01)
    # An entered 0 can be a default that somebody filled in, so the earlier
    # loss still counts.
    assert class_4(50_000, 0) == pytest.approx([29_000, 1_000, 1_000, 0], abs=0.01)
    # Income of £22,000 took £22,000, of which that year's £10,000 of trade
    # profits used £10,000. The other £8,000 of the loss waits for its trade.
    mixed = class_4(12_000, profit=10_000)
    assert mixed == pytest.approx([12_000, 8_000, 0, 8_000], abs=0.01)
    # The cap (ITA 2007 s. 24A) allowed £50,000, and that year's trade profits
    # of £60,000 used all of it and, as on main, £10,000 of the rest.
    capped = class_4(90_000, profit=60_000, loss=80_000)
    assert capped == pytest.approx([0, 20_000, 0, 20_000], abs=0.01)


def test_post_tax_income_counts_what_it_deducts_the_tax_on():
    # £100,000 less £32,625 of Income Tax and £1,198.60 of Class 4.
    received = simulate(2026, [manager(200_000, 100_000)])
    without = simulate(2026, [manager(200_000, 0)])
    name = "post_tax_income"
    rise = received.calculate(name, 2026)[0] - without.calculate(name, 2026)[0]
    assert rise == pytest.approx(66_176.4, abs=0.1)
    before = simulate(2025, [manager(200_000, 100_000)])
    before_without = simulate(2025, [manager(200_000, 0)])
    assert before.calculate(name, 2025)[0] == before_without.calculate(name, 2025)[0]


def test_a_capital_gains_reform_moves_only_the_other_gains():
    reform = {
        "gov.hmrc.cgt.higher_rate": {"2026": 0.4},
        "gov.hmrc.cgt.additional_rate": {"2026": 0.4},
    }
    people = [manager(200_000, 100_000, 50_000), manager(200_000, 0, 50_000)]
    law = simulate(2026, people)
    changed = simulate(2026, people, reform=reform)
    response = changed.calculate("capital_gains_behavioural_response", 2026)
    assert response[1] < 0
    assert response[0] == pytest.approx(response[1], rel=1e-4)
    np.testing.assert_allclose(
        changed.calculate("carried_interest_profits", 2026), [72_500, 0]
    )
    for simulation, rate in ((law, 0.24), (changed, 0.4)):
        np.testing.assert_allclose(
            simulation.calculate("marginal_tax_rate_on_capital_gains", 2026),
            [rate, rate],
            atol=1e-3,
        )


def test_the_marginal_step_leaves_out_carried_interest_taxed_as_income():
    # £2,000 of other gains and a step of £1,000 come to the exempt £3,000. The
    # £2 million of carried interest would make a step of £2,002.
    reform = {
        "gov.hmrc.cgt.higher_rate": {"2026": 0.4},
        "gov.hmrc.cgt.additional_rate": {"2026": 0.4},
    }
    people = [manager(200_000, 2_000_000, 2_000), manager(200_000, 0, 2_000)]
    simulation = simulate(2026, people, reform=reform)
    rates = simulation.calculate("marginal_tax_rate_on_capital_gains", 2026)
    np.testing.assert_allclose(rates, 0, atol=1e-6)
    response = simulation.calculate("capital_gains_behavioural_response", 2026)
    np.testing.assert_allclose(response, 0, atol=1e-3)


@pytest.mark.parametrize("over, award", [(-0.01, 1_600), (0, 1_600), (0.01, 0)])
@pytest.mark.parametrize(
    "wages, carried", [(18_799.13, 112_001.20), (57_998.50, 57_933.10)]
)
def test_income_up_to_100_000_keeps_tax_free_childcare(wages, carried, over, award):
    # 72.5% of £112,001.20 is £81,200.87, which makes £100,000.00. Of £57,933.10 it
    # is £42,001.4975, which makes a quarter of a penny less.
    simulation = Simulation(
        situation={
            "people": {
                "parent": {
                    "age": {2026: 45},
                    **{
                        name: {2026: value}
                        for name, value in manager(wages + over, carried).items()
                    },
                },
                "child": {"age": {2026: 5}, "childcare_expenses": {2026: 8_000}},
            },
            "benunits": {
                "family": {
                    "members": ["parent", "child"],
                    "would_claim_uc": {2026: False},
                }
            },
            "households": {
                "home": {"members": ["parent", "child"], "region": {2026: "LONDON"}}
            },
        }
    )
    # 20% of £8,000, up to and including £100,000 of income.
    assert simulation.calculate("tax_free_childcare", 2026).sum() == award


@pytest.mark.parametrize("copies", [1, 2])
@pytest.mark.parametrize("receipts", [(0.40, 0.41), (0.41, 0.40)])
def test_selected_households_keep_their_own_receipts(receipts, copies):
    # Both receipts are one float32 number. 72.5% of £131,072.40 is £95,027.49,
    # which with £20,072.51 of pay less £15,100 of relief makes £100,000.00.
    # A penny more of the receipt goes over the limit.
    people, benunits, homes = {}, {}, {}
    for i, pennies in enumerate(receipts):
        facts = manager(20_072.51, 131_072 + pennies)
        facts["pension_contributions_relief"] = 15_100
        people[f"parent_{i}"] = {
            "age": {2026: 45},
            **{name: {2026: value} for name, value in facts.items()},
        }
        people[f"child_{i}"] = {"age": {2026: 5}, "childcare_expenses": {2026: 8_000}}
        members = [f"parent_{i}", f"child_{i}"]
        benunits[f"family_{i}"] = {"members": members, "would_claim_uc": {2026: False}}
        homes[f"home_{i}"] = {"members": members, "region": {2026: "LONDON"}}
    simulation = Simulation(
        situation={"people": people, "benunits": benunits, "households": homes}
    )
    award = 1_600 if receipts[1] == 0.40 else 0
    second = np.array([False, False, True, True])
    with household_subset(simulation, "second", second, copies=copies) as subset:
        held = subset.simulation.calculate("tax_free_childcare", 2026, map_to="benunit")
        assert held.tolist() == [award] * copies
    held = simulation.calculate("tax_free_childcare", 2026, map_to="benunit")
    assert held[1] == award


@pytest.mark.parametrize("carried, repaid", [(0, 444), (2_000, 580.5), (4_000, 711)])
def test_carried_interest_brings_a_borrower_into_self_assessment(carried, repaid):
    # Plan 5, 9% above £25,000: £30,000 of wages and 72.5% of the carried interest.
    # Without a return, 12 months of £37 on the wages alone.
    borrower = manager(30_000, carried, student_loan_plan="PLAN_5")
    simulation = simulate(2026, [borrower])
    assert simulation.calculate("student_loan_repayment", 2026)[0] == pytest.approx(
        repaid, abs=0.01
    )


def test_hbai_income_counts_what_it_deducts_the_tax_on():
    # £100,000 less £32,625 of Income Tax and £1,198.60 of Class 4.
    received = simulate(2026, [manager(200_000, 100_000)])
    without = simulate(2026, [manager(200_000, 0)])
    name = "hbai_household_net_income"
    rise = received.calculate(name, 2026)[0] - without.calculate(name, 2026)[0]
    assert rise == pytest.approx(66_176.4, abs=0.1)
    # In 2025-26 it is a capital gain, which HBAI leaves out with its tax.
    before = simulate(2025, [manager(200_000, 100_000)])
    before_without = simulate(2025, [manager(200_000, 0)])
    assert before.calculate(name, 2025)[0] == before_without.calculate(name, 2025)[0]


def test_universal_credit_ignores_carried_interest_and_its_class_4():
    def parent(carried):
        trader = manager(0, carried, self_employment_income=20_000, age=30)
        return simulate(2026, [trader, {"age": 5}], benunits=[["person_0", "person_1"]])

    received, without = parent(20_000), parent(0)
    for name in ("uc_national_insurance_on_trade", "universal_credit"):
        value = without.calculate(name, 2026)[0]
        assert value > 0
        assert received.calculate(name, 2026)[0] == pytest.approx(value, abs=0.02)


@pytest.mark.parametrize("region", ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"])
def test_means_tests_ignore_carried_interest_and_the_tax_on_it(region):
    # Pensioners: one with a small profit, one with a small wage, and one
    # with a State Pension and a profit who claims help with rent.
    def households(carried):
        people = [
            manager(0, carried, age=70, self_employment_income=6_000),
            manager(6_000, carried, age=70),
            manager(
                0, carried, age=70, state_pension=13_500, self_employment_income=9_000
            ),
        ]
        names = [f"person_{i}" for i in range(3)]
        return Simulation(
            situation={
                "people": {
                    name: {key: {2026: value} for key, value in person.items()}
                    for name, person in zip(names, people)
                },
                "benunits": {f"unit_{n}": {"members": [n]} for n in names},
                "households": {
                    f"home_{n}": {
                        "members": [n],
                        "region": {2026: region},
                        "rent": {2026: 9_000},
                        "council_tax": {2026: 1_800},
                        "tenure_type": {2026: "RENT_FROM_COUNCIL"},
                    }
                    for n in names
                },
            }
        )

    without, received = households(0), households(60_000)
    assert (without.calculate("pension_credit_income", 2026) > 0).all()
    for name in (
        "pension_credit_income",
        "housing_benefit_applicable_income",
        "income_support_applicable_income",
        "council_tax_reduction_applicable_income",
        "pension_credit",
        "housing_benefit",
        "council_tax_benefit",
    ):
        np.testing.assert_allclose(
            received.calculate(name, 2026),
            without.calculate(name, 2026),
            atol=0.05,
            err_msg=name,
        )


def test_universal_credit_ignores_the_lost_allowances():
    # £300,000 of carried interest takes the Personal Allowance, and £60,000
    # the couple's Marriage Allowance. Neither changes the award.
    def award(single, couple):
        people = [
            manager(9_000, single, age=30),
            manager(14_000, couple, age=30),
            manager(3_000, 0, age=30),
            {"age": 6},
        ]
        units = [["person_0"], ["person_1", "person_2", "person_3"]]
        simulation = simulate(2026, people, benunits=units)
        return [
            simulation.calculate(name, 2026)
            for name in ("universal_credit", "uc_income_tax_on_earnings")
        ]

    without, received = award(0, 0), award(300_000, 60_000)
    assert without[0][1] > 0
    for expected, actual in zip(without, received):
        np.testing.assert_allclose(actual, expected, atol=0.05)


def test_housing_benefit_split_at_october_2026_ignores_carried_interest():
    # Housing Benefit works 2026-27 out in two parts for a home in specified
    # accommodation, from the income before its annual deductions.
    def award(carried):
        claimant = manager(12_000, carried, age=45)
        simulation = Simulation(
            situation={
                "people": {
                    "person": {key: {2026: value} for key, value in claimant.items()}
                },
                "benunits": {
                    "benunit": {
                        "members": ["person"],
                        "would_claim_housing_benefit": {2026: True},
                        "would_claim_uc": {2026: False},
                        "in_specified_or_temporary_accommodation": {2026: True},
                    }
                },
                "households": {
                    "household": {
                        "members": ["person"],
                        "region": {2026: "NORTH_EAST"},
                        "rent": {2026: 7_000},
                        "tenure_type": {2026: "RENT_FROM_COUNCIL"},
                    }
                },
            }
        )
        return simulation.calculate("housing_benefit", 2026)[0]

    without = award(0)
    assert without > 0
    assert award(20_000) == pytest.approx(without, abs=0.05)
    assert award(50_000) == pytest.approx(without, abs=0.05)


def test_mixed_age_couples_esa_ignores_carried_interest():
    def limit(carried):
        people = [
            manager(0, carried, age=60, private_pension_income=9_000),
            manager(0, 0, age=70, state_pension=6_000),
        ]
        people[0]["esa_income_reported"] = 9_000
        simulation = simulate(2026, people, benunits=[["person_0", "person_1"]])
        return simulation.calculate("esa_income_mixed_age_limit", 2026)

    assert limit(0).max() > 0
    np.testing.assert_allclose(limit(30_000), limit(0), atol=0.05)


def test_income_tax_goes_on_where_the_gains_projection_ends():
    # A projection that ends in 2027 cannot give 2028 gains. Income Tax then
    # leaves carried interest out and says so. Capital Gains Tax stops.
    projection = CapitalGainsProjection(
        name="ends-in-2027",
        base_year=2026,
        annual_growth={2027: 0.1},
        source="Synthetic growth rates for an engineering test",
        vintage="2026-12-24",
        assumptions="None",
    )

    def simulation(carried, entered=None):
        situation = {
            "people": {
                "person": {
                    "age": {2026: 45},
                    "employment_income": {2026: 30_000, 2028: 30_000},
                    "capital_gains_before_response": {2026: 50_000},
                    "capital_gains_carried_interest": {2026: carried},
                }
            },
            "benunits": {"benunit": {"members": ["person"]}},
            "households": {"household": {"members": ["person"]}},
        }
        if entered is not None:
            person = situation["people"]["person"]
            person["capital_gains_before_response"][2028] = entered
            person["capital_gains_carried_interest"][2028] = entered
        return Simulation(situation=situation, capital_gains_projection=projection)

    with warnings.catch_warnings():
        warnings.simplefilter("error", UnprojectedCarriedInterestWarning)
        without = simulation(0).calculate("income_tax", 2028)
    # £17,430 at 20%.
    assert without[0] == pytest.approx(3_486, abs=0.05)

    beyond = simulation(20_000)
    with pytest.warns(UnprojectedCarriedInterestWarning, match="ends-in-2027"):
        assert beyond.calculate("income_tax", 2028)[0] == pytest.approx(3_486, abs=0.05)
    with pytest.raises(ValueError, match="ends-in-2027"):
        beyond.calculate("capital_gains_tax", 2028)

    # Within the projection it counts: 72.5% of £20,000 with a year's growth of
    # 10% for everybody's gains together, so less for one person's.
    population = beyond.tax_benefit_system.parameters(
        "2027-01-01"
    ).gov.economic_assumptions.yoy_growth.ons.population
    assert beyond.calculate("carried_interest_profits", 2027)[0] == pytest.approx(
        14_500 * 1.1 / (1 + population), abs=0.05
    )
    # The year's own amounts need no projection: 72.5% of £20,000 at 20%.
    supplied = simulation(20_000, entered=20_000)
    assert supplied.calculate("income_tax", 2028)[0] == pytest.approx(6_386, abs=0.05)


def test_drawn_people_are_taxed_as_if_the_profits_were_a_trade():
    """Income Tax and Class 4 match those on the same profits entered as
    self-employment above the trading allowance's reach."""
    rng = np.random.default_rng(23)
    wages = rng.integers(0, 250_000, 100)
    carried = rng.choice([0, 5_000, 17_338, 69_338, 400_000], 100)
    received = simulate(2026, [manager(int(w), int(c)) for w, c in zip(wages, carried)])
    traded = simulate(
        2026,
        [
            {
                "employment_income": int(w),
                "self_employment_income": 0.725 * float(c),
                "trading_allowance_deduction": 0,
            }
            for w, c in zip(wages, carried)
        ],
    )
    for name in ("income_tax", "ni_class_4"):
        np.testing.assert_allclose(
            received.calculate(name, 2026), traded.calculate(name, 2026), atol=0.1
        )


def test_billions_of_carried_interest_do_not_stop_the_response():
    """£2,048 of other gains is below the exempt amount, so no rate applies. At
    £20 billion the next stored amount is £2,048 away and £1,000 more is lost."""
    situation = {
        "people": {
            "a": {
                "age": {2026: 45},
                "employment_income": {2026: 200_000},
                "capital_gains_before_response": {2026: 20_000_002_048},
                "capital_gains_carried_interest": {2026: 20_000_000_000},
            }
        },
        "benunits": {"b": {"members": ["a"]}},
        "households": {"h": {"members": ["a"], "region": {2026: "LONDON"}}},
    }
    reform = {
        "gov.hmrc.cgt.higher_rate": {"2026": 0.4},
        "gov.hmrc.cgt.additional_rate": {"2026": 0.4},
    }
    simulation = Simulation(situation=situation, reform=reform)
    for name in (
        "marginal_tax_rate_on_capital_gains",
        "capital_gains_behavioural_response",
        "capital_gains_tax",
    ):
        assert simulation.calculate(name, 2026).tolist() == [0], name


@pytest.mark.parametrize("child_age", [17, 22])
def test_a_childs_carried_interest_counts_for_a_students_grants(child_age):
    """Regulation 42(2) counts income from all sources, less the tax on it."""
    child = {
        "age": {year: child_age - 2026 + year for year in (2024, 2025, 2026)},
        "maintenance_income": {year: 19_000 for year in (2024, 2025, 2026)},
        "capital_gains_before_response": {2026: 20_000},
        "capital_gains_carried_interest": {2026: 20_000},
    }
    if child_age == 22:
        child["is_dependent_child_for_student_support"] = {2026: True}
    student = {
        "age": {2026: 50},
        "is_parent": {2026: True},
        "would_claim_parents_learning_allowance": {2026: True},
        "parents_learning_allowance_course_eligible": {2026: True},
    }
    simulation = Simulation(
        situation={
            "people": {"student": student, "child": child},
            "benunits": {"family": {"members": ["student", "child"]}},
            "households": {
                "home": {
                    "members": ["student", "child"],
                    "region": {2026: "LONDON"},
                }
            },
        }
    )
    # £14,500 is taxable: £1,930 x 20% and x 6% come off the £39,000.
    income = simulation.calculate("student_support_child_net_income", 2026)[1]
    assert income == pytest.approx(39_000 - 386 - 115.80, abs=0.01)
    # The £19,000 alone is above the £18,957.98 at which the allowance ends.
    assert simulation.calculate("parents_learning_allowance", 2026).sum() == 0
