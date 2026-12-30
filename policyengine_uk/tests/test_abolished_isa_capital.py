import pytest
from policyengine_core.parameters import ParameterNode
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation


def assess(asset, variable, age, year, switch=None):
    class Abolish(Reform):
        def apply(self):
            self.parameters.gov.add_child(
                "abolitions",
                ParameterNode(
                    "gov.abolitions",
                    data={variable: {"values": {"2028-01-01": True}}},
                ),
            )

    class Neutralize(Reform):
        def apply(self):
            self.neutralize_variable(variable)

    person = {"age": {year: age}}
    household = {
        "members": ["renter"],
        "region": {year: "LONDON"},
        "tenure_type": {year: "RENT_PRIVATELY"},
    }
    holder = household if asset == "unit_and_investment_trusts" else person
    holder[asset] = {year: 30_000}
    simulation = Simulation(
        situation={
            "people": {"renter": person},
            "benunits": {
                "unit": {
                    "members": ["renter"],
                    "guarantee_credit": {year: 0},
                    "housing_benefit_on_passporting_benefit": {year: False},
                }
            },
            "households": {"home": household},
        },
        reform={"abolish": Abolish, "neutralize": Neutralize}.get(switch),
    )
    if switch and year == 2028:
        assert simulation.calculate(variable, year)[0] == 0
    return {
        benefit: simulation.calculate(f"{benefit}_assessable_capital", year)[0]
        for benefit in ("uc", "housing_benefit", "income_support", "pension_credit")
    }


def check_switches(asset, variable, age, value):
    expected = {
        "uc": value,
        "housing_benefit": value,
        "income_support": value,
        "pension_credit": value if age == 70 else 0,
    }
    assert assess(asset, variable, age, 2028) == expected
    assert assess(asset, variable, age, 2027, "abolish") == expected
    zero = dict.fromkeys(expected, 0)
    assert assess(asset, variable, age, 2028, "neutralize") == zero
    assert assess(asset, variable, age, 2028, "abolish") == zero


@pytest.mark.parametrize("age", [50, 70])
def test_cash_isa_abolished(age):
    check_switches("cash_isa_balance", "cash_isa", age, 30_000)


@pytest.mark.parametrize("age, value", [(50, 22_500), (70, 30_000)])
def test_lifetime_isa_abolished(age, value):
    # Below age 60, the 25% withdrawal charge leaves £22,500.
    check_switches("lifetime_isa_balance", "lifetime_isa_countable_capital", age, value)


def test_share_capital_abolished():
    # Trusts count at full value without sale expenses.
    check_switches(
        "unit_and_investment_trusts",
        "share_like_capital_without_sale_expenses",
        50,
        30_000,
    )


def test_share_total_abolished():
    check_switches("unit_and_investment_trusts", "share_like_capital", 50, 30_000)
