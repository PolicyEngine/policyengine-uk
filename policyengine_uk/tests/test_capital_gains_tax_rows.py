"""capital_gains_tax works its bands out for people with gains only.

Most people have no gains, and the exemption passes cost far more than the rest
of the formula. The Gift Aid charge reads this tax in every comparison of
allowance choices, so the cost counts many times over. All households here are
made up.

Invariants:

1. A person's tax has the same bits whoever else is in the simulation, with
   people without gains around them or not.
2. A person without gains pays exactly nothing.
3. The passes see only the people with gains.
4. An income that is not a number still gives a tax that is not a number, with
   or without gains, so checks for broken values keep seeing it.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

YEAR = 2025
GAIN_INPUTS = (
    "capital_gains_badr",
    "capital_gains_investors_relief",
    "capital_gains_residential_property",
    "capital_gains_carried_interest",
)


def made_up_people(count, seed):
    """Incomes across every band; gains on each schedule and beyond the total."""
    rng = np.random.default_rng(seed)
    gains = rng.lognormal(10, 1.8, count).round(2)
    people = {
        "employment_income": where_drawn(rng, 0.8, rng.lognormal(10.3, 1.1, count)),
        "capital_gains_before_response": gains,
        "gift_aid": where_drawn(rng, 0.4, rng.lognormal(6, 1.5, count)),
        "personal_pension_contributions": where_drawn(
            rng, 0.4, rng.lognormal(7, 1.2, count)
        ),
    }
    for name in GAIN_INPUTS:
        people[name] = where_drawn(rng, 0.4, gains * rng.uniform(0, 1.3, count))
    return people


def where_drawn(rng, share, values):
    return np.where(rng.random(len(values)) < share, values, 0).round(2)


def simulate(people):
    """One adult per household, from arrays."""
    count = len(people["employment_income"])
    situation = {
        "people": {
            f"p{i}": {
                "age": {YEAR: 40},
                **{name: {YEAR: float(v[i])} for name, v in people.items()},
            }
            for i in range(count)
        },
        "benunits": {f"b{i}": {"members": [f"p{i}"]} for i in range(count)},
        "households": {f"h{i}": {"members": [f"p{i}"]} for i in range(count)},
    }
    return Simulation(situation=situation)


def tax(people):
    return np.asarray(simulate(people).calculate("capital_gains_tax", YEAR))


def with_people_without_gains(people, copies):
    """The same people, with ``copies`` of them who have no gains between each."""
    spread = {}
    for name, values in people.items():
        others = np.zeros_like(values) if "capital_gains" in name else values
        spread[name] = np.stack([values] + [others] * copies, axis=1).ravel()
    return spread


@pytest.mark.parametrize("seed", range(3))
def test_the_tax_has_the_same_bits_among_people_without_gains(seed):
    people = made_up_people(120, seed)
    alone = tax(people)
    among = tax(with_people_without_gains(people, 2)).reshape(-1, 3)

    assert (alone > 0).sum() > 60
    assert alone.dtype == among.dtype
    assert alone.tobytes() == among[:, 0].tobytes()
    assert not among[:, 1:].any()


def test_nobody_with_gains_gives_nil_for_everyone():
    people = made_up_people(5, 0)
    for name in people:
        if "capital_gains" in name:
            people[name] = np.zeros(5)
    assert tax(people).tolist() == [0] * 5


def test_the_exemption_passes_see_only_people_with_gains(monkeypatch):
    people = made_up_people(4, 0)
    simulation = simulate(with_people_without_gains(people, 9))
    variable = simulation.tax_benefit_system.get_variable("capital_gains_tax")
    module = variable.get_formula(YEAR).__globals__
    take, sizes = module["_take"], set()

    def counted(amount, band_left):
        sizes.add(len(amount))
        return take(amount, band_left)

    monkeypatch.setitem(module, "_take", counted)
    simulation.calculate("capital_gains_tax", YEAR)
    assert sizes == {4}


def test_an_income_that_is_not_a_number_still_shows():
    people = made_up_people(4, 0)
    for name in people:
        if "capital_gains" in name:
            people[name][:2] = 0
    simulation = simulate(people)
    # The engine refuses such an input, so store it as a calculated value.
    income = np.asarray(simulation.calculate("net_income", YEAR)).copy()
    income[[0, 2]] = np.nan
    simulation.get_holder("net_income").put_in_cache(
        income, simulation.default_calculation_period or YEAR, "default"
    )
    result = np.asarray(simulation.calculate("capital_gains_tax", YEAR))
    assert np.isnan(result).tolist() == [True, False, True, False]
