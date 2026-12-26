from policyengine_uk import Simulation
import pytest


def family(
    year,
    earnings,
    *,
    children=(5,),
    region="SCOTLAND",
    interest=0,
    costs=(),
    rent=0,
    hours=10,
    history=False,
):
    years = [year - 1, year] if history else [year]

    def annual(value):
        return {y: value for y in years}

    people = {}
    for i, wage in enumerate(earnings):
        people[f"adult{i}"] = {
            "age": annual(42),
            "employment_income": annual(wage),
            "weekly_hours": annual(hours),
        }
    people["adult0"].update(
        child_tax_credit_reported=annual(1),
        working_tax_credit_reported=annual(int(hours >= 16)),
        housing_benefit_reported=annual(int(bool(rent))),
        savings_interest_income=annual(interest),
    )
    for i, age in enumerate(children):
        people[f"child{i}"] = {"age": {y: age + y - year for y in years}}
    for name, amount in costs:
        people[name]["childcare_expenses"] = annual(amount)
    return Simulation(
        situation={
            "people": people,
            "benunits": {
                "family": {"members": list(people), "would_claim_uc": annual(False)}
            },
            "households": {
                "home": {
                    "members": list(people),
                    "region": annual(region),
                    **(
                        {
                            "tenure_type": annual("RENT_FROM_COUNCIL"),
                            "rent": annual(rent),
                        }
                        if rent
                        else {}
                    ),
                }
            },
        }
    )


@pytest.mark.parametrize("region", ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"])
@pytest.mark.parametrize("second,award", [(14508.05, 26), (14508.06, 0)])
def test_joint_income_minimum(region, second, award):
    # £2,938.25 less £2,912.25 or £2,912.26 after flooring 41% of excess.
    sim = family(2022, [9600.02, second], children=(4,), region=region)
    assert sim.calculate("child_tax_credit", 2022)[0] == award
    assert sim.calculate("cost_of_living_means_tested_payment", 2022)[0] == (
        650 if award else 0
    )
    assert sum(sim.calculate("scottish_child_payment", 2022)) == (
        1140 if award and region == "SCOTLAND" else 0
    )


@pytest.mark.parametrize(
    "wages,interest,award",
    [
        ([10000.02, 18362.18], 0, 26),
        ([10000.02, 18362.20], 0, 0),
        ([10000, 18362.22], 0, 0),
        ([10000.02], 18662.20, 0),
        ([10000.02], 18662.18, 26),
    ],
)
def test_earnings_and_interest(wages, interest, award):
    # £300 interest disregard. £3,456.55 less £3,430.55 or £3,430.56.
    sim = family(2024, wages, interest=interest, costs=[("child0", 10000)])
    assert sim.calculate("child_tax_credit", 2024)[0] == award
    assert sum(sim.calculate("tax_free_childcare", 2024)) == (0 if award else 2000)


@pytest.mark.parametrize("history", [True, False])
def test_first_payment_precedes_new_award(history):
    sim = family(2023, [10000, 16552], children=(4,), history=history)
    if history:
        assert sim.calculate("child_tax_credit", 2022)[0] == 0
    assert sim.calculate("child_tax_credit", 2023)[0] == pytest.approx(26.37)
    assert sum(sim.calculate("scottish_child_payment", 2023)) == 1300
    assert sim.calculate("cost_of_living_means_tested_payment", 2023)[0] == 300 + 299


def test_cap_replaced_in_northern_ireland():
    sim = family(
        2024,
        [7955],
        children=(8, 8, 15),
        region="NORTHERN_IRELAND",
        rent=12000,
        hours=0,
    )
    # Isolate the cap with the full council rent covered before capping.
    sim.set_input("housing_benefit_pre_benefit_cap", 2024, [12000])
    # Three individual elements and one family element add 3 x £1.55 + £2.50.
    cap = 3984 + 3 * 1.55 + 2.50
    assert sim.calculate("child_tax_credit", 2024)[0] == pytest.approx(
        3 * 3456.55 + 547.50
    )
    for name, amount in [
        ("benefit_cap_reduction", cap),
        ("housing_benefit", 12000 - cap),
        ("northern_ireland_benefit_cap_payment", cap),
    ]:
        assert sim.calculate(name, 2024)[0] == pytest.approx(amount)


@pytest.mark.parametrize(
    "costs,daily",
    [([("adult0", 20800)], 25), ([("child0", 10400), ("child1", 10400)], 42.86)],
)
def test_charged_children(costs, daily):
    sim = family(2024, [10000], children=(5, 5), hours=30, costs=costs)
    assert sim.calculate("WTC_childcare_element", 2024)[0] == pytest.approx(
        daily * 365 * 0.7
    )


@pytest.mark.parametrize(
    "previous,current,expected", [(26, 0, 301), (0, 26, 599), (26, 26, 900), (0, 0, 0)]
)
def test_payment_qualifying_years(previous, current, expected):
    sim = family(2023, [10000, 16552], history=True)
    for year, amount in [(2022, previous), (2023, current)]:
        sim.set_input("child_tax_credit", year, [amount])
    assert sim.calculate("cost_of_living_means_tested_payment", 2023)[0] == expected
