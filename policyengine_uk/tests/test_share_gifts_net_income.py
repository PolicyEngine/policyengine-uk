"""Qualifying investment gifts under ITA 2007 ss. 23, 25, 58 and 431."""

from functools import partial
from random import Random

import pytest

from policyengine_uk import Simulation


@pytest.fixture(scope="module")
def household():
    template = Simulation(situation={"people": {"adult": {"age": {2026: 40}}}})
    return partial(_household, template)


def _household(template, salary, gift, region="LONDON", *, child=False, **inputs):
    adult = {
        "age": 40,
        "employment_income": salary,
        "charitable_investment_gifts": gift,
        **inputs,
    }
    people = {"adult": {name: {2026: value} for name, value in adult.items()}}
    family = {}
    if child:
        people["child"] = {"age": {2026: 8}}
        family["child_benefit"] = {2026: 1_200}
    simulation = template.clone(clone_tax_benefit_system=False)
    simulation.build_from_situation(
        {
            "people": people,
            "benunits": {"family": {"members": list(people), **family}},
            "households": {"home": {"members": list(people), "region": {2026: region}}},
        }
    )
    simulation.input_variables = simulation.get_known_variables()
    simulation.calculated_periods = []
    return lambda name: simulation.calculate(name, 2026)[0]


def test_salary_of_110000_and_10000_of_shares(household):
    value = household(110_000, 10_000)
    assert value("income_tax") == pytest.approx(37_700 * 0.20 + 49_730 * 0.40)
    assert value("adjusted_net_income") == 100_000
    assert value("personal_allowance") == 12_570
    assert value("earned_taxable_income") == 87_430
    assert value("tax_free_childcare_meets_income_requirements")
    assert value("extended_childcare_entitlement_meets_income_requirements")


def test_investment_gift_reduces_pension_taper_income(household):
    value = household(280_000, 30_000)
    # FA 2004 s.228ZA(4)-(5) start from Step 2 net income, below £260,000.
    assert value("pension_annual_allowance") == 60_000
    # £280,000 and £280,000.01 are stored as the same 32-bit number. The higher
    # counts, and £250,000.01 is stored as £250,000.02.
    for test in ("adjusted", "threshold"):
        assert value(f"pension_annual_allowance_{test}_income") == pytest.approx(
            250_000, abs=0.02
        )


def test_child_benefit_charge_at_lower_limit(household):
    value = household(60_200, 200, child=True)
    assert value("CB_HITC") == 0
    assert value("adjusted_net_income") == 60_000


def test_scottish_advanced_rate(household):
    value = household(110_000, 10_000, "SCOTLAND")
    # Both ends of the restored £5,000 fall in the 45% band.
    tapered = household(110_000, 10_000, "SCOTLAND", personal_allowance=7_570)
    assert tapered("income_tax") - value("income_tax") == pytest.approx(2_250)
    assert value("earned_taxable_income") == 87_430


def test_gift_limited_to_available_income_before_gift_aid(household):
    assert household(5_000, 6_000)("adjusted_net_income") == 0
    assert household(5_000, 6_000, gift_aid=80)("adjusted_net_income") == -100
    value = household(5_000, 6_000, employee_pension_contributions=500)
    assert value("adjusted_net_income") == 0


def test_supplied_adjusted_income_already_reflects_gift(household):
    value = household(110_000, 10_000, adjusted_net_income=98_000)
    assert value("adjusted_net_income") == 98_000
    assert value("net_income") == 108_000
    assert value("earned_taxable_income") == 85_430


def test_uncategorised_deductions_still_only_reduce_taxable_income(household):
    value = household(90_000, 5_000, other_deductions=1_000)
    assert value("adjusted_net_income") == 85_000
    assert value("earned_taxable_income") == 71_430


def test_untapered_taxpayers_deduct_gift_once(household):
    draws = Random(3533)
    for region in ("LONDON", "SCOTLAND"):
        for _ in range(10):
            salary = draws.randint(1, 100_000)
            gift = draws.randint(0, salary)
            value = household(salary, gift, region)
            assert value("earned_taxable_income") == max(0, salary - gift - 12_570)


@pytest.mark.parametrize("gift", [4_999, 5_000, 5_001, 60_000])
def test_supplied_income_restores_only_available_gift(household, gift):
    value = household(
        5_000,
        gift,
        adjusted_net_income=max(0, 5_000 - gift),
        student_loan_plan="PLAN_5",
    )
    assert value("student_loan_repayment") == 0
    assert value("net_income") == 5_000
    assert value("earned_taxable_income") == 0


def test_zero_supplied_income_without_known_earnings(household):
    assert household(0, 60_000, adjusted_net_income=0)("net_income") == 0


def test_employee_relief_uses_income_before_gift(household):
    value = household(
        5_000, 60_000, adjusted_net_income=0, employee_pension_contributions=500
    )
    assert value("net_income") == 5_000


@pytest.mark.parametrize(
    "couple_input",
    ["is_married", "is_couple", "relation_type", "is_parent", "is_claimant_or_partner"],
)
def test_younger_partner_pays_child_benefit_charge_without_gifts(couple_input):
    people = {
        "older": {"age": {2026: 50}, "employment_income": {2026: 20_000}},
        "younger": {"age": {2026: 29}, "employment_income": {2026: 90_000}},
        "child": {"age": {2026: 5}},
    }
    family = {"members": list(people), "would_claim_child_benefit": {2026: True}}
    if couple_input in ("is_parent", "is_claimant_or_partner"):
        for name, person in people.items():
            person[couple_input] = {2026: name != "child"}
    else:
        family[couple_input] = {
            2026: "COUPLE" if couple_input == "relation_type" else True
        }
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": {"family": family},
            "households": {
                "home": {"members": list(people), "region": {2026: "LONDON"}}
            },
        }
    )
    # £27.05 per week for 52 weeks, rounded down under ITEPA s.681C(3).
    assert simulation.calculate("CB_HITC", 2026).tolist() == [0, 1_406, 0]


@pytest.mark.parametrize("supplied", [False, True])
@pytest.mark.parametrize("gift", [-10_000, 0, 10_000])
def test_negative_gift_is_nil(household, supplied, gift):
    relief = max(0, gift)
    ani = 100_000 - relief
    inputs = {"adjusted_net_income": ani} if supplied else {}
    value = household(100_000, gift, **inputs)
    assert value("adjusted_net_income") == ani
    assert value("personal_allowance") == 12_570
    assert value("net_income") == 100_000
    assert value("allowances") == 12_570 + relief
    assert value("income_tax") == pytest.approx(27_432 - 0.4 * relief)


def test_childcare_penny_above_limit():
    people = {
        "donor": {
            "age": {2026: 40},
            "employment_income": {2026: 140_409.71},
            "charitable_investment_gifts": {2026: 40_409.70},
        },
        "partner": {"age": {2026: 38}, "employment_income": {2026: 30_000}},
        "child": {"age": {2026: 2}, "childcare_expenses": {2026: 8_000}},
    }
    sim = Simulation(
        situation={
            "people": people,
            "benunits": {"family": {"members": list(people)}},
            "households": {
                "home": {"members": list(people), "region": {2026: "LONDON"}}
            },
        }
    )
    assert not sim.calculate(
        "extended_childcare_entitlement_meets_income_requirements", 2026
    )[0]
    assert not sim.calculate("tax_free_childcare_meets_income_requirements", 2026)[0]
    assert sim.calculate("extended_childcare_entitlement", 2026)[0] == pytest.approx(
        0, abs=0.01
    )


def test_full_charge_at_pension_limit():
    sim = Simulation(
        situation={
            "people": {
                "parent": {
                    "age": {2018: 65},
                    "private_pension_income": {2018: 96_227.62},
                    "charitable_investment_gifts": {2018: 36_227.62},
                },
                "child": {"age": {2018: 8}},
            },
            "benunits": {
                "family": {
                    "members": ["parent", "child"],
                    "child_benefit": {2018: 1_076.40},
                }
            },
        }
    )
    # £60,000 reaches the last 1% step, so charge all 52 × £20.70 rounded down.
    assert sim.calculate("CB_HITC", 2018)[0] == pytest.approx(1_076, abs=0.01)


def test_full_personal_allowance_withdrawal(household):
    value = household(131_624.77, 6_484.77)
    assert value("personal_allowance") == pytest.approx(0, abs=0.01)


@pytest.mark.parametrize("limit", [60_000, 80_000, 100_000, 125_140])
def test_gifts_either_side_of_limit(limit):
    # Keep each input penny distinguishable even when their sum is not.
    rng = Random(3533)
    people = {}
    expected = []
    for _ in range(300):
        gift = rng.randint(500_000, 10_000_000)
        for penny in (-1, 0, 1):
            people[str(len(people))] = {
                "age": {2026: 45},
                "employment_income": {2026: limit + penny / 100},
                "private_pension_income": {2026: gift / 100},
                "charitable_investment_gifts": {2026: gift / 100},
            }
            expected.append(limit + penny / 100)
    sim = Simulation(situation={"people": people})
    actual = sim.calculate("adjusted_net_income", 2026)
    assert actual == pytest.approx(expected, abs=0.01)
    assert list(actual < limit) == [x < limit for x in expected]
    assert list(actual > limit) == [x > limit for x in expected]


@pytest.mark.parametrize("penny, allowance", [(-1, 1_000), (0, 1_000), (1, 500)])
def test_supplied_income_at_savings_limit(penny, allowance):
    inputs = {
        "age": 40,
        "adjusted_net_income": 50_270 + penny / 100,
        "savings_interest_income": 22_309.38,
        "dividend_income": 121_184.30 + penny / 100,
        "charitable_investment_gifts": 93_223.68,
    }
    sim = Simulation(
        situation={
            "people": {"donor": {k: {2022: v} for k, v in inputs.items()}},
            "households": {
                "home": {"members": ["donor"], "region": {2022: "SCOTLAND"}}
            },
        }
    )
    assert sim.calculate("savings_allowance", 2022)[0] == pytest.approx(
        allowance, abs=0.01
    )
    if penny == 0:
        # £37,700 less £5,000 starting rate, £1,000 savings and £2,000 dividend bands.
        assert sim.calculate("income_tax", 2022)[0] == pytest.approx(
            29_700 * 0.0875, abs=0.01
        )


@pytest.mark.parametrize("gift", [11_999, 12_000, 12_001])
def test_unused_allowance_after_supplied_income(household, gift):
    remaining = max(0, 12_000 - gift)
    value = household(12_000, gift, adjusted_net_income=remaining)
    assert value("unused_personal_allowance") == pytest.approx(
        12_570 - remaining, abs=0.01
    )


@pytest.mark.parametrize("dividends", [69_999, 75_000])
def test_parent_owes_charge_even_when_child_earns_more(dividends):
    sim = Simulation(
        situation={
            "people": {
                "parent": {
                    "age": {2022: 45},
                    "employment_income": {2022: 80_000},
                    "charitable_investment_gifts": {2022: 10_000},
                    "is_claimant_or_partner": {2022: True},
                },
                "child": {
                    "age": {2022: 17},
                    "dividend_income": {2022: dividends},
                    "is_claimant_or_partner": {2022: False},
                },
            },
            "benunits": {
                "family": {
                    "members": ["parent", "child"],
                    "child_benefit": {2022: 1_133.60},
                }
            },
        }
    )
    # Only partners compete under s.681B. The parent owes all 52 × £21.80, floored.
    assert sim.calculate("CB_HITC", 2022) == pytest.approx([1_133, 0], abs=0.01)
