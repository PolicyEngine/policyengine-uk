import numpy as np
import pytest

from policyengine_uk import Simulation


@pytest.mark.parametrize(
    "capital",
    [0.0, float(np.finfo(np.float32).smallest_subnormal)],
    ids=["zero", "subnormal"],
)
def test_uc_share_like_capital_with_underflow_raised(capital):
    # Universal Credit Regulations 2013 reg 72(1) assumes no income from
    # capital below £6,000. With no other income or additions, a single
    # claimant aged 25 or over gets the standard allowance under reg 36(1).
    # In 2025 this pays 12 × £400.14 = £4,801.68.
    sim = Simulation(
        situation={
            "people": {
                "person": {
                    "age": {2025: 30},
                    "stocks_and_shares_isa_balance": {2025: capital},
                }
            },
            "benunits": {
                "unit": {"members": ["person"], "would_claim_uc": {2025: True}}
            },
            "households": {
                "home": {"members": ["person"], "share_like_capital": {2025: capital}}
            },
        }
    )
    with np.errstate(under="raise"):
        award = sim.calculate("universal_credit", 2025)[0]
    assert award == pytest.approx(4_801.68, abs=0.01)
    assert sim.calculate("stocks_and_shares_isa_countable_capital", 2025)[0] == capital


def test_uc_capital_stocks_are_not_prorated_in_monthly_calculations():
    situation = {
        "people": {"person": {"age": {"2026": 30}}},
        "benunits": {
            "benunit": {
                "members": ["person"],
                "would_claim_uc": {"2026": True},
            }
        },
        "households": {
            "household": {
                "members": ["person"],
                "savings": {"2026": 12_000},
                "other_residential_property_value": {"2026": 12_000},
                "other_residential_property_secured_debt": {"2026": 5_000},
                "corporate_wealth": {"2026": 12_000},
            }
        },
    }
    simulation = Simulation(situation=situation)

    assert simulation.calculate("savings", "2026-01")[0] == 12_000
    assert simulation.calculate("corporate_wealth", "2026-01")[0] == 12_000
    assert (
        simulation.calculate("other_residential_property_secured_debt", "2026-01")[0]
        == 5_000
    )
    # Savings at face value; property and shares less 10% for the expenses
    # of sale, and the property less its mortgage (UC Regs 2013 reg. 49(1)):
    # 12,000 + (10,800 - 5,000) + 10,800.
    assert simulation.calculate("uc_assessable_capital", "2026-01")[0] == 28_600
    assert not simulation.calculate("is_uc_eligible", "2026-01")[0]


def test_pension_credit_capital_stocks_are_not_prorated_monthly():
    situation = {
        "people": {"person": {"age": {"2026": 70}}},
        "benunits": {"benunit": {"members": ["person"]}},
        "households": {
            "household": {
                "members": ["person"],
                "savings": {"2026": 12_000},
                "owned_land": {"2026": 12_000},
                "corporate_wealth": {"2026": 12_000},
            }
        },
    }
    simulation = Simulation(situation=situation)

    assert simulation.calculate("savings", "2026-01")[0] == 12_000
    # Land and shares less 10% for the expenses of sale (SPC Regs 2002
    # reg. 19(a)): 12,000 + 2 * 10,800.
    assert (
        simulation.calculate("pension_credit_assessable_capital", "2026-01")[0]
        == 33_600
    )


def test_itemised_share_like_stocks_are_not_prorated_monthly():
    stocks = {
        "savings": 1_000,
        "corporate_wealth": 12_000,
        "directly_held_shares": 4_000,
        "unit_and_investment_trusts": 3_000,
        "stocks_and_shares_isa": 2_000,
    }
    for age, capital in (
        (30, "uc_assessable_capital"),
        (70, "pension_credit_assessable_capital"),
    ):
        situation = {
            "people": {"person": {"age": {"2026": age}}},
            "benunits": {"benunit": {"members": ["person"]}},
            "households": {
                "household": {
                    "members": ["person"],
                    **{name: {"2026": value} for name, value in stocks.items()},
                }
            },
        }
        simulation = Simulation(situation=situation)

        for name, value in stocks.items():
            assert simulation.calculate(name, "2026-01")[0] == value, name
        # 12,000 less the unit trusts and ISA (5,000): the 4,000 of shares
        # and the 3,000 not itemised.
        assert simulation.calculate("share_like_capital_with_sale_expenses", "2026-01")[
            0
        ] == (7_000)
        # Shares and the part not itemised less 10% for the expenses of
        # sale; unit trusts and the ISA at their withdrawal value:
        # 1,000 + 90% of 7,000 + 3,000 + 2,000 = 1,000 + 6,300 + 5,000.
        assert simulation.calculate(capital, "2026-01")[0] == 12_300, capital
