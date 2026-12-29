"""Taking the deferred surcharge out of tax raises net income by that amount.

The deferral's income test can read net income, as the OBR's costing did (2
April 2026, para. 1.13). Net income there is hbai_household_net_income, which
does not deduct the surcharge, so the test does not depend on its own result.

A reform that removes the surcharge itself leaves nothing to defer.

The penny checks cover selected combinations of income and savings.
Share reconciliation and calculated household income can retain rounding errors.
"""

import random

import numpy as np
import pytest
from policyengine_core.parameters import Parameter, ParameterNode
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation

YEAR = 2028
DEFERRAL = "gov.hmrc.council_tax.high_value_surcharge.deferral"
OBR_COSTING = {
    # Net income under £30,000: the limit is the highest income that passes.
    "income.limit": 29_999.99,
    "income.sources": ["hbai_household_net_income"],
    "capital.limit": 1_000_000_000_000,
    "require_both_tests": True,
    "disability_route": False,
    "take_up": 0.75,
}


def situation(earnings, **home):
    return {
        "people": {"owner": {"age": {YEAR: 50}, "employment_income": {YEAR: earnings}}},
        "benunits": {"benunit": {"members": ["owner"]}},
        "households": {
            "home": {
                "members": ["owner"],
                "region": {YEAR: "LONDON"},
                "tenure_type": {YEAR: "OWNED_OUTRIGHT"},
                "main_residence_value": {YEAR: 2_300_000},
                "savings": {YEAR: 100_000},
                **{name: {YEAR: amount} for name, amount in home.items()},
            }
        },
    }


def simulation(earnings, changes):
    return Simulation(
        situation=situation(earnings, council_tax=0),
        reform={
            f"{DEFERRAL}.{name}": {str(YEAR): value} for name, value in changes.items()
        },
    )


def neutralise(name):
    class Neutralise(Reform):
        def apply(self):
            self.neutralize_variable(name)

    return Neutralise


def abolish(name):
    """A reform that abolishes a variable through gov.abolitions, which the
    baseline does not hold."""

    class Abolish(Reform):
        def apply(self):
            gov = self.parameters.gov
            if "abolitions" not in gov.children:
                gov.add_child("abolitions", ParameterNode("gov.abolitions", data={}))
            gov.abolitions.add_child(
                name,
                Parameter(
                    f"gov.abolitions.{name}",
                    data={"values": {f"{YEAR}-01-01": True}},
                ),
            )

    return Abolish


def value(sim, variable):
    return float(sim.calculate(variable, YEAR)[0])


@pytest.mark.parametrize("band", [None, True, False])
@pytest.mark.parametrize("reverse", [False, True])
def test_other_households_band_decision_does_not_block_pip(band, reverse):
    homes = ["pip", "other"]
    if reverse:
        homes.reverse()
    data = {"people": {}, "benunits": {}, "households": {}}
    for name in homes:
        inputs = situation(96_000, savings=60_000)
        data["people"][name] = inputs["people"]["owner"]
        data["benunits"][name] = {"members": [name]}
        data["households"][name] = {**inputs["households"]["home"], "members": [name]}
    data["people"]["pip"]["pip_dl"] = {YEAR: 8_500}
    if band is not None:
        data["households"]["other"]["has_council_tax_disabled_band_reduction"] = {
            YEAR: band
        }

    sim = Simulation(situation=data)
    deferred = sim.calculate("high_value_council_tax_surcharge_deferred", YEAR)
    assert deferred[homes.index("pip")] == 2_500
    assert deferred[homes.index("other")] == (2_500 if band else 0)


@pytest.mark.parametrize(
    "category, expected", [("UNKNOWN", 2_500), ("NOT_DISREGARDED", 0)]
)
def test_negative_band_decision_leaves_disregard_route_open(category, expected):
    data = situation(
        96_000, savings=60_000, has_council_tax_disabled_band_reduction=False
    )
    data["people"]["owner"].update(
        pip_dl={YEAR: 8_500},
        council_tax_liability_disregard_category={YEAR: category},
    )
    sim = Simulation(situation=data)
    assert value(sim, "high_value_council_tax_surcharge_deferred") == expected


def test_the_switch_raises_net_income_by_the_deferred_amount():
    owed = simulation(35_000, {"deduct_from_tax": False})
    paid = simulation(35_000, {"deduct_from_tax": True})
    assert value(owed, "high_value_council_tax_surcharge_deferred") == 2_500
    assert value(paid, "high_value_council_tax_surcharge_deferred") == 2_500
    for variable, change in {
        "household_tax": -2_500,
        "gov_tax": -2_500,
        "household_net_income": 2_500,
        "hbai_household_net_income": 0,
    }.items():
        assert value(paid, variable) - value(owed, variable) == pytest.approx(
            change, abs=0.01
        ), variable


@pytest.mark.parametrize(
    "earnings, deferred",
    [
        # Income tax £4,686 (20% of £23,430) and National Insurance £1,874.40
        # (8% of £23,430) leave £29,439.60, under £30,000.
        (36_000, 1_875),
        # Income tax £5,486 and National Insurance £2,194.40 leave £32,319.60.
        (40_000, 0),
    ],
)
def test_the_obr_costing_assumption_tests_net_income(earnings, deferred):
    sim = simulation(earnings, {**OBR_COSTING, "deduct_from_tax": True})
    assert value(sim, "high_value_council_tax_surcharge_deferred") == deferred
    assert value(sim, "high_value_council_tax_surcharge") == 2_500 - deferred


@pytest.mark.parametrize(
    "reform, entered, deferred",
    [
        (neutralise("high_value_council_tax_surcharge"), {}, 0),
        (
            neutralise("high_value_council_tax_surcharge"),
            {"high_value_council_tax_surcharge_deferral_eligible": True},
            0,
        ),
        (abolish("high_value_council_tax_surcharge"), {}, 0),
        # Without ordinary council tax the surcharge is still charged.
        (neutralise("council_tax"), {}, 2_500),
    ],
)
def test_removing_the_surcharge_leaves_nothing_to_defer(reform, entered, deferred):
    # Earnings of £20,000 pass the income test.
    sim = Simulation(situation=situation(20_000, **entered), reform=reform)
    assert value(sim, "high_value_council_tax_surcharge") == deferred
    assert value(sim, "high_value_council_tax_surcharge_deferred") == deferred
    if not entered:
        eligible = value(sim, "high_value_council_tax_surcharge_deferral_eligible")
        assert eligible == (deferred > 0)


@pytest.mark.parametrize("take_up, deferred", [(0, 0), (0.75, 1_875), (1, 2_500)])
def test_take_up_is_a_share_of_the_charge(take_up, deferred):
    sim = simulation(20_000, {"take_up": take_up, "deduct_from_tax": True})
    assert value(sim, "high_value_council_tax_surcharge_deferred") == deferred
    assert value(sim, "high_value_council_tax_surcharge") == 2_500 - deferred


@pytest.mark.parametrize("take_up", [-0.25, 1.25, float("nan")])
def test_take_up_outside_0_to_1_is_refused(take_up):
    sim = simulation(20_000, {"take_up": take_up, "deduct_from_tax": True})
    with pytest.raises(ValueError, match="take_up is a share, so it must be from 0"):
        sim.calculate("high_value_council_tax_surcharge", YEAR)


def split(rng, total, parts):
    """Whole pence that add up to ``total``, at random."""
    cuts = sorted(rng.randint(0, total) for _ in range(parts - 1))
    return [end - start for start, end in zip([0, *cuts], [*cuts, total])]


def couples(homes):
    """One couple aged 50 for each home, from (home, first, second) amounts in
    pence."""
    people, benunits, households = {}, {}, {}
    for i, (home, *adults) in enumerate(homes):
        members = [f"a{i}", f"b{i}"]
        for name, amounts in zip(members, adults):
            people[name] = {
                "age": {YEAR: 50},
                **{key: {YEAR: pence / 100} for key, pence in amounts.items()},
            }
        benunits[f"u{i}"] = {"members": members}
        households[f"h{i}"] = {
            "members": members,
            "region": {YEAR: "LONDON"},
            "tenure_type": {YEAR: "OWNED_OUTRIGHT"},
            "main_residence_value": {YEAR: 2_300_000},
            **{key: {YEAR: pence / 100} for key, pence in home.items()},
        }
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )


def test_many_kinds_of_income_meet_the_limit_to_the_penny():
    rng = random.Random(2492)
    kinds = [
        "employment_income",
        "statutory_sick_pay",
        "private_pension_income",
        "savings_interest_income",
        "other_investment_income",
        "dividend_income",
    ]
    homes, within = [], []
    for i in range(400):
        # £35,000.00 or £35,000.01 between the two, with savings over the limit.
        # Most of it is the first adult's pay, because the larger an amount is,
        # the less finely 32 bits hold it. Half of the time that pay also covers
        # expenses that come off it.
        second = rng.randint(0, 20_000)
        others = rng.randint(0, 200_000)
        expenses = rng.randint(0, 500_000) if i % 4 > 1 else 0
        pay = 3_500_000 + i % 2 - second - others + expenses
        first = dict(zip(kinds, [pay, *split(rng, others, 5)]))
        first["employment_expenses"] = expenses
        second = dict(zip(kinds, split(rng, second, 6)))
        homes.append(({"savings": 10_000_000}, first, second))
        within.append(i % 2 == 0)
    eligible = couples(homes).calculate(
        "high_value_council_tax_surcharge_deferral_eligible", YEAR
    )
    np.testing.assert_array_equal(eligible, within)


def test_isas_and_savings_meet_the_limit_to_the_penny():
    rng = random.Random(2171)
    homes, within = [], []
    for i in range(400):
        # Each Lifetime ISA counts at 75%, to the nearest penny (halves up).
        lifetime = [rng.randint(0, 900_000) for _ in range(2)]
        cash = [rng.randint(0, 100_000) for _ in range(2)]
        counted = sum((3 * pence + 2) // 4 for pence in lifetime) + sum(cash)
        savings = 1_600_000 + i % 2 - counted
        adults = [
            {
                "employment_income": 5_000_000,
                "lifetime_isa_balance": balance,
                "cash_isa_balance": cash_balance,
            }
            for balance, cash_balance in zip(lifetime, cash)
        ]
        homes.append(({"savings": savings}, *adults))
        within.append(i % 2 == 0)
    eligible = couples(homes).calculate(
        "high_value_council_tax_surcharge_deferral_eligible", YEAR
    )
    np.testing.assert_array_equal(eligible, within)
