"""LISA capital transfers reach fiscal totals without becoming current income."""

from copy import deepcopy

import numpy as np
import pytest

from policyengine_uk import Simulation


pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def test_lisa_bonus_and_charge_reach_only_their_declared_fiscal_totals():
    """Source amounts: 2400*25%=600 bonus; gross2000*25%=500 charge.

    Routing capital transfers outside household current income is the explicit
    accounting contract for2584, not an additional statutory income definition.
    Supplied balances are separate stocks and must not be updated by the flows.
    """
    situation = {
        "people": {
            "person": {
                "age": {2026: 35},
                "employment_income": {2026: 30_000},
                "lifetime_isa_balance": {2026: 10_000},
            }
        },
        "benunits": {"benunit": {"members": ["person"]}},
        "households": {
            "household": {
                "members": ["person"],
                "country": {2026: "ENGLAND"},
                "savings": {2026: 1_000},
            }
        },
    }
    with_flows = deepcopy(situation)
    with_flows["people"]["person"].update(
        lifetime_isa_payments={2026: 2_400},
        lifetime_isa_withdrawals={2026: 2_000},
    )
    baseline = Simulation(situation=situation)
    changed = Simulation(situation=with_flows)

    assert changed.calculate("lifetime_isa_bonus", 2026).tolist() == [600]
    assert changed.calculate("lifetime_isa_withdrawal_charge", 2026).tolist() == [500]
    for variable, expected in (("gov_spending", 600), ("gov_tax", 500)):
        difference = changed.calculate(variable, 2026) - baseline.calculate(
            variable, 2026
        )
        assert difference.tolist() == pytest.approx([expected], abs=0.01), variable
    for variable in (
        "household_market_income",
        "household_benefits",
        "household_tax",
        "household_net_income",
        "hbai_household_net_income",
        "lifetime_isa_balance",
        "lifetime_isa_countable_capital",
        "uc_assessable_capital",
    ):
        assert changed.calculate(variable, 2026).tolist() == pytest.approx(
            baseline.calculate(variable, 2026).tolist(), abs=0.01
        ), variable


CASH_INTEREST_CHARGE = "gov.hmrc.isa.cash_interest_charge.in_effect"


@pytest.mark.parametrize(
    "reform, charge", [({}, 0), ({CASH_INTEREST_CHARGE: True}, 24)]
)
def test_noncash_isa_interest_charge_reaches_tax_and_final_current_income_once(
    reform, charge
):
    """In 2027-28, 100 of ISA interest is untaxed, or gives 24 tax in a reform.

    SI 2026/1218 reg. 12 revokes the charge from 6 April 2027, so current law
    has none. A reform that sets it charges the savings basic rate in force for
    the year (SI 2026/1018 reg. 15, its reg. 22A(3)), 24% from 2027-28 after
    Budget 2026.
    """
    situation = {
        "people": {
            "person": {
                "age": {2027: 35},
                "employment_income": {2027: 30_000},
            }
        },
        "benunits": {"benunit": {"members": ["person"]}},
        "households": {
            "household": {"members": ["person"], "country": {2027: "ENGLAND"}}
        },
    }
    with_return = deepcopy(situation)
    with_return["people"]["person"]["non_cash_isa_cash_interest"] = {2027: 100}
    baseline = Simulation(situation=situation)
    changed = Simulation(situation=with_return, reform=reform)
    assert changed.calculate("isa_cash_interest_flat_rate_charge", 2027).tolist() == [
        charge
    ]
    for variable, expected in (
        ("market_income", 100),
        ("capital_income", 100),
        ("household_market_income", 100),
        ("gov_tax", charge),
        ("household_tax", charge),
        ("household_net_income", 100 - charge),
        ("hbai_household_net_income", 100 - charge),
        ("income_tax", 0),
    ):
        difference = changed.calculate(variable, 2027) - baseline.calculate(
            variable, 2027
        )
        assert difference.tolist() == pytest.approx([expected], abs=0.01), variable


GDP_INDEX = "gov.economic_assumptions.indices.obr.per_capita.gdp"
INTEREST_INDEX = "gov.economic_assumptions.indices.obr.per_capita.savings_income"
ISA_INCOME_PAIRS = [
    ("individual_savings_account_dividend_income", "dividend_income", [100, 125, 150]),
    ("non_cash_isa_cash_interest", "savings_interest_income", [100, 150, 200]),
]


def income_household(observations):
    return {
        "people": {
            "person": {
                "age": {2026: 35, 2027: 35, 2028: 35},
                **observations,
            }
        },
        "benunits": {"benunit": {"members": ["person"]}},
        "households": {"household": {"members": ["person"]}},
    }


def controlled_income_growth():
    from policyengine_uk.model_api import Scenario

    return Scenario(
        parameter_changes={
            GDP_INDEX: {"2026": 100, "2027": 125, "2028": 150},
            INTEREST_INDEX: {"2026": 100, "2027": 150, "2028": 200},
        },
        applied_before_data_load=True,
    )


@pytest.mark.parametrize("isa, ordinary, levels", ISA_INCOME_PAIRS)
@pytest.mark.parametrize("observations", ["base", "later", "zero", "absent"])
def test_new_isa_income_uses_the_ordinary_counterpart_index(
    isa, ordinary, levels, observations
):
    if observations == "absent":
        inputs = {}
    else:
        amounts = {2026: 0 if observations == "zero" else 100}
        if observations == "later":
            amounts[2027] = 300
        inputs = {isa: deepcopy(amounts), ordinary: deepcopy(amounts)}
    simulation = Simulation(
        situation=income_household(inputs), scenario=controlled_income_growth()
    )
    for year in (2028, 2027, 2026):
        if observations in ("zero", "absent"):
            expected = 0
        elif observations == "later" and year >= 2027:
            expected = 300 * levels[year - 2026] / levels[1]
        else:
            expected = 100 * levels[year - 2026] / levels[0]
        actual = simulation.calculate(isa, year).tolist()
        assert actual == pytest.approx([expected], abs=0.01)
        assert actual == pytest.approx(
            simulation.calculate(ordinary, year).tolist(), abs=0.01
        )
    if observations in ("base", "later"):
        assert simulation.calculate(isa, 2028)[0] > 100
        assert simulation.calculate(isa, 2026).tolist() == [100]
    if observations == "later":
        assert simulation.calculate(isa, 2027).tolist() == [300]


ISA_TOTAL = "individual_savings_account_interest_income"
ISA_DETAIL = "non_cash_isa_cash_interest"


def isa_interest(*people):
    """One adult for each (ISA totals by year, non-cash details by year)."""
    members = {
        f"person{i}": {
            "age": {2026: 40},
            **({ISA_TOTAL: dict(totals)} if totals else {}),
            **({ISA_DETAIL: dict(details)} if details else {}),
        }
        for i, (totals, details) in enumerate(people)
    }
    return Simulation(
        situation={
            "people": members,
            "benunits": {name: {"members": [name]} for name in members},
            "households": {name: {"members": [name]} for name in members},
        },
        reform={"gov.hmrc.isa.cash_interest_charge.in_effect": {"2027": True}},
    )


# Interest grows by 6.00% into 2027-28 and by 4.96% into 2028-29, so a part of
# £475 in 2026-27 grows to £503.50 and then £528.47.
@pytest.mark.parametrize(
    "totals, details, in_2027, in_2028",
    [
        # The total entered again for 2027 bounds the part: 500, then
        # 500 x 1.0496.
        ({2026: 500, 2027: 500}, {2026: 475}, 500, 524.80),
        ({2026: 500, 2027: 0}, {2026: 475}, 0, 0),
        # A total above the part leaves it alone, and so does no new total.
        ({2026: 500, 2027: 600}, {2026: 475}, 503.50, 528.47),
        ({2026: 500}, {2026: 475}, 503.50, 528.47),
        # Only the detail is entered, so it is the total.
        ({}, {2026: 475}, 503.50, 528.47),
        # A part entered for the year stays as entered. Carried on from there,
        # it is at most the total: 500 x 1.0496, not 550 x 1.0496.
        ({2026: 500, 2027: 500}, {2026: 475, 2027: 550}, 550, 524.80),
        # A detail newer than the total supplies the total: 700 x 1.0496.
        ({2026: 500}, {2026: 475, 2027: 700}, 700, 734.72),
        # A total first entered for a later year: 510 x 1.0496 = 535.30.
        ({2027: 490}, {2026: 475}, 490, 514.30),
        ({2027: 510}, {2026: 475}, 503.50, 528.47),
    ],
)
def test_a_carried_isa_detail_is_at_most_the_total(totals, details, in_2027, in_2028):
    simulation = isa_interest((totals, details))
    for year, expected in ((2028, in_2028), (2027, in_2027)):
        detail = simulation.calculate(ISA_DETAIL, year)[0]
        assert detail == pytest.approx(expected, abs=0.02), year
    assert simulation.calculate(ISA_DETAIL, 2026).tolist() == [475]
    # The optional manager charge is 24% of the part.
    assert simulation.calculate("isa_cash_interest_flat_rate_charge", 2027)[
        0
    ] == pytest.approx(0.24 * in_2027, abs=0.02)


def test_another_persons_isa_total_does_not_bound_the_detail():
    """Core stores 0 for a person left out of an input that another has."""
    simulation = isa_interest(
        ({2026: 500, 2027: 500}, {2026: 475}),
        ({2026: 500}, {2026: 475}),
        ({}, {2026: 475}),
        ({2026: 500, 2027: 0}, {2026: 475}),
    )
    expected = [500, 503.50, 503.50, 0]
    for source in (simulation, simulation.clone()):
        assert source.calculate(ISA_DETAIL, 2027).tolist() == pytest.approx(
            expected, abs=0.02
        )
    # An array set directly gives every person a total.
    simulation.set_input(ISA_TOTAL, 2027, [500, 490, 480, 0])
    assert simulation.calculate(ISA_DETAIL, 2027).tolist() == pytest.approx(
        [500, 490, 480, 0], abs=0.02
    )


def test_a_total_entered_in_a_branch_bounds_the_detail_there_only():
    simulation = isa_interest(({2026: 500}, {2026: 475}))
    assert simulation.calculate(ISA_DETAIL, 2027)[0] == pytest.approx(503.50, abs=0.02)
    branch = simulation.get_branch("lower_total")
    branch.set_input(ISA_TOTAL, 2027, [490])
    assert branch.calculate(ISA_DETAIL, 2027).tolist() == [490]
    assert simulation.calculate(ISA_DETAIL, 2027)[0] == pytest.approx(503.50, abs=0.02)


def test_drawn_histories_keep_the_detail_within_the_total():
    """Totals and details entered for drawn years, against a hand ledger."""
    growth = {2027: 1.0600, 2028: 1.0496, 2029: 1.0472, 2030: 1.0530}
    rng = np.random.default_rng(1862)
    bounded = 0
    for _ in range(25):
        totals, details = (
            {
                year: int(rng.integers(0, 1_000))
                for year in range(2026, 2031)
                if rng.random() < 0.4
            }
            for _ in range(2)
        )
        simulation = isa_interest((totals, details))
        # Each amount as it was last entered, grown since: (year, amount).
        total = detail = (0, 0)
        for year in range(2026, 2031):
            total = (total[0], total[1] * growth.get(year, 1))
            detail = (detail[0], detail[1] * growth.get(year, 1))
            if year in totals:
                total = (year, totals[year])
            if year in details:
                detail = (year, details[year])
            expected = detail[1]
            if year not in details and total[0] and total[0] >= detail[0]:
                expected = min(detail[1], total[1])
                bounded += expected < detail[1]
            assert simulation.calculate(ISA_DETAIL, year)[0] == pytest.approx(
                expected, abs=0.03
            ), (totals, details, year)
            assert simulation.calculate(ISA_TOTAL, year)[0] == pytest.approx(
                detail[1] if detail[0] > total[0] else total[1], abs=0.03
            ), (totals, details, year)
    assert bounded > 10


def test_uprated_isa_components_reach_income_once():
    inputs = {
        name: {2026: 100}
        for name in (
            "dividend_income",
            "individual_savings_account_dividend_income",
            "savings_interest_income",
            "non_cash_isa_cash_interest",
        )
    }
    simulation = Simulation(
        situation=income_household(inputs), scenario=controlled_income_growth()
    )
    for variable in ("market_income", "capital_income"):
        assert simulation.calculate(variable, 2027).tolist() == pytest.approx(
            [550], abs=0.01
        )
        assert simulation.calculate(variable, 2026).tolist() == pytest.approx(
            [400], abs=0.01
        )
    for variable in (
        "non_cash_isa_cash_interest",
        "individual_savings_account_interest_income",
        "tax_free_savings_income",
        "taxable_savings_interest_income",
    ):
        assert simulation.calculate(variable, 2027).tolist() == pytest.approx(
            [150], abs=0.01
        )
    assert simulation.calculate("dividend_income", 2027).tolist() == pytest.approx(
        [125], abs=0.01
    )


def test_lisa_medical_input_is_specific_to_withdrawal_charge():
    people = {}
    for number, (age, flag) in enumerate(
        ((35, None), (35, False), (35, True), (60, False))
    ):
        person = {"age": {2026: age}, "lifetime_isa_withdrawals": {2026: 2_000}}
        if flag is not None:
            person["lifetime_isa_terminally_ill"] = {2026: flag}
        people[f"person{number}"] = person
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": {name: {"members": [name]} for name in people},
            "households": {name: {"members": [name]} for name in people},
        }
    )
    assert simulation.calculate("lifetime_isa_withdrawal_charge", 2026).tolist() == [
        500,
        500,
        0,
        0,
    ]
    assert "lifetime_isa_terminally_ill" in simulation.tax_benefit_system.variables
    assert "is_terminally_ill" not in simulation.tax_benefit_system.variables
