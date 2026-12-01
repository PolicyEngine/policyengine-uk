import pytest

from policyengine_uk import Simulation


@pytest.mark.parametrize(
    "year, claimant, income, paid, expected",
    [
        pytest.param(
            2025,
            "younger",
            (70_000, 70_000),
            1_354.60,
            [0, 677, 0],
            id="younger-claimant",
        ),
        pytest.param(
            2025, "older", (70_000, 70_000), 1_354.60, [677, 0, 0], id="older-claimant"
        ),
        pytest.param(
            2025,
            "older",
            (69_999, 70_000),
            1_354.60,
            [0, 677, 0],
            id="higher-income-partner",
        ),
        pytest.param(
            2023,
            "younger",
            (55_000, 55_000),
            1_000.99,
            [0, 500, 0],
            id="pre-2024-younger-claimant",
        ),
    ],
)
def test_child_benefit_charge_follows_claimant_or_strictly_higher_income_partner(
    year, claimant, income, paid, expected
):
    ids = ("older", "younger", "child")
    people = {
        "older": {"age": {year: 40}, "adjusted_net_income": {year: income[0]}},
        "younger": {"age": {year: 30}, "adjusted_net_income": {year: income[1]}},
        "child": {"age": {year: 5}},
    }
    people[claimant]["is_child_benefit_claimant"] = {year: True}
    results = []
    for order in (ids, ids[::-1]):
        simulation = Simulation(
            situation={
                "people": {name: people[name] for name in order},
                "benunits": {
                    "family": {"members": list(ids), "child_benefit": {year: paid}}
                },
                "households": {"home": {"members": list(ids)}},
            }
        )
        amounts = dict(
            zip(
                simulation.persons.ids,
                simulation.calculate("CB_HITC", year),
                strict=True,
            )
        )
        results.append([amounts[name] for name in ids])
        liable = dict(
            zip(
                simulation.persons.ids,
                simulation.calculate(
                    "is_liable_for_high_income_child_benefit_charge", year
                ),
                strict=True,
            )
        )
        assert [liable[name] for name in ids] == [amount > 0 for amount in expected]
        charges = dict(
            zip(
                simulation.persons.ids,
                simulation.calculate("income_tax_charges", year),
                strict=True,
            )
        )
        assert charges == amounts
    assert results == [expected, expected]


@pytest.mark.parametrize("with_axes", [False, True], ids=["situation", "axes"])
def test_child_benefit_charge_uses_each_weeks_partnership_and_rounds_once(with_axes):
    # One week under condition A and two weeks under B. The payment for the
    # Monday before the tax year belongs to the previous tax year.
    ids = ("a", "b", "child")
    people = {
        "a": {"age": {2025: 40}, "adjusted_net_income": {2025: 70_000}},
        "b": {"age": {2025: 40}, "adjusted_net_income": {2025: 80_000}},
        "child": {"age": {2025: 5}},
    }
    people["a"]["child_benefit_paid_in_week"] = {
        "2025-03-31": 26.05,
        "2025-04-07": 26.05,
        "2025-04-14": 26.55,
        "2025-04-21": 26.55,
    }
    people["a"]["child_benefit_partner_id_in_week"] = {
        "2025-04-14": "b",
        "2025-04-21": "b",
    }
    results = []
    expected = {"a": 13, "b": 53, "child": 0}
    if with_axes:
        expected = {"a0": 39, "b0": 0, "child0": 0, "a1": 13, "b1": 53, "child1": 0}
    for order in (ids, ids[::-1]):
        situation = {
            "people": {name: people[name] for name in order},
            "benunits": {
                "family": {"members": list(ids), "child_benefit": {2025: 79.15}}
            },
            "households": {"home": {"members": list(ids)}},
        }
        if with_axes:
            situation["axes"] = [
                [
                    {
                        "name": "adjusted_net_income",
                        "period": 2025,
                        "count": 2,
                        "index": order.index("b"),
                        "min": 70_000,
                        "max": 80_000,
                    }
                ]
            ]
        simulation = Simulation(situation=situation)
        assert "child_benefit_paid_in_week" not in simulation.dataset.person
        assert "child_benefit_partner_id_in_week" not in simulation.dataset.person
        charges = simulation.calculate("CB_HITC", 2025)
        results.append(dict(zip(simulation.persons.ids, charges, strict=True)))
    assert results == [expected, expected]


def test_blank_weekly_child_benefit_partner_id_means_no_partner():
    situation = {
        "people": {
            "claimant": {
                "age": {2025: 40},
                "adjusted_net_income": {2025: 70_000},
                "child_benefit_paid_in_week": {"2025-04-07": 26.05},
                "child_benefit_partner_id_in_week": {"2025-04-07": ""},
            },
            "": {"age": {2025: 40}, "adjusted_net_income": {2025: 80_000}},
        },
        "benunits": {"family": {"members": ["claimant", ""]}},
        "households": {"home": {"members": ["claimant", ""]}},
    }
    simulation = Simulation(situation=situation)
    assert dict(
        zip(simulation.persons.ids, simulation.calculate("CB_HITC", 2025), strict=True)
    ) == {"claimant": 13, "": 0}
