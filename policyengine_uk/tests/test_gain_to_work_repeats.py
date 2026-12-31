"""calculate_gain_to_work calculates net income once for each set of earnings.

It takes each adult out of work and puts them into work in turn, and used to
calculate household_net_income each time, even on earnings already tried
(#1836). The results stay the same to the bit.
"""

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.dynamics import participation as p

NET_INCOME = "household_net_income"
REFORM = {"gov.hmrc.income_tax.rates.uk[0].rate": {"2015-01-01.2030-12-31": 0.05}}


def homes(year, *pays, region="NORTH_EAST", second_family=False):
    """One household for each tuple of the adults' pay, the eldest first."""
    situation = {"people": {}, "benunits": {}, "households": {}}
    for i, pay in enumerate(pays):
        members = [f"adult {i} {j}" for j in range(len(pay))]
        for j, (name, amount) in enumerate(zip(members, pay)):
            situation["people"][name] = {
                "age": {year: 50 - j},
                "gender": {year: "FEMALE" if (i + j) % 2 else "MALE"},
                "employment_income": {year: amount},
                "hours_worked": {year: 1_800 if amount > 0 else 0},
            }
        child = f"child {i}"
        situation["people"][child] = {"age": {year: 6}}
        families = [members + [child]]
        if second_family:
            families = [members[:1] + [child], members[1:]]
        for k, family in enumerate(filter(None, families)):
            situation["benunits"][f"family {i} {k}"] = {"members": family}
        situation["households"][f"home {i}"] = {
            "members": members + [child],
            "region": {year: region},
        }
    return situation


def count(monkeypatch):
    """The simulations household_net_income's formula runs for."""
    runs = []
    real = Simulation._run_formula

    def counted(self, variable, population, period):
        if variable.name == NET_INCOME:
            runs.append(self)
        return real(self, variable, population, period)

    monkeypatch.setattr(Simulation, "_run_formula", counted)
    return runs


def calculated_every_time(sim, year, count_adults, wages):
    """What the function did before: a fresh calculation for every step."""
    pay = sim.calculate("employment_income", year).copy()
    net = sim.calculate(NET_INCOME, year, map_to="person")
    adult_index = sim.calculate("adult_index", year)
    result = {"in_work_income": net.copy(), "out_of_work_income": net.copy()}
    potential = {
        "in_work_income": np.where(pay > 0, pay, wages).astype(pay.dtype),
        "out_of_work_income": np.zeros_like(pay),
    }
    for i in range(1, count_adults + 1):
        adult = adult_index == i
        for name, earnings in potential.items():
            sim.reset_calculations()
            sim.set_input("employment_income", year, np.where(adult, earnings, pay))
            again = sim.calculate(NET_INCOME, year, map_to="person")
            result[name][adult] = again[adult]
    sim.reset_calculations()
    sim.set_input("employment_income", year, pay)
    result["gain_to_work"] = result["in_work_income"] - result["out_of_work_income"]
    return pd.DataFrame(result)


# Each is the income before any step, then one for each different set of
# earnings: as they are, and with one adult's changed.
@pytest.mark.parametrize(
    "pays, wages, runs",
    [
        # One earner: as they are, the earner out, the other in. It was 5.
        ([(28_000, 0)], [0, 15_000, 0], 1 + 3),
        # Two earners: as they are, and each out. It was 5.
        ([(28_000, 9_000)], [0, 0, 0], 1 + 3),
        # Nobody works and there is no wage to give them: as they are. It was 5.
        ([(0, 0)], [0, 0, 0], 1 + 1),
        # No second adult to try, so nothing is repeated.
        ([(28_000,)], [0, 0], 1 + 2),
        # Both kinds in each place: four different sets, as before.
        ([(28_000, 0), (0, 9_000)], [0, 12_000, 0, 12_000, 0, 0], 1 + 4),
    ],
    ids=["one earner", "two earners", "no wage", "one adult", "all differ"],
)
def test_net_income_is_calculated_once_for_each_set_of_earnings(
    monkeypatch, pays, wages, runs
):
    simulation = Simulation(situation=homes(2025, *pays))
    calculated = count(monkeypatch)
    wages = np.array(wages, float)
    now = p.calculate_gain_to_work(
        simulation, 2025, count_adults=2, imputed_wages=wages
    )
    assert len(calculated) == runs
    # The steps that reuse a result have to give the income of a fresh one.
    before = calculated_every_time(
        Simulation(situation=homes(2025, *pays)), 2025, 2, wages
    )
    pd.testing.assert_frame_equal(now[before.columns], before, check_exact=True)


def test_a_participation_step_calculates_each_side_four_times(monkeypatch):
    from policyengine_uk.dynamics import labour_supply

    monkeypatch.setattr(
        labour_supply,
        "calculate_excluded_from_labour_supply_responses",
        lambda *args: np.zeros(3, dtype=bool),
    )
    simulation = Simulation(situation=homes(2025, (28_000, 0)), reform=REFORM)
    calculated = count(monkeypatch)
    p.apply_participation_responses(simulation, 2025)
    # Both sides run their trial steps on copies with the same reform
    # status as the simulation whose earnings they measure.
    baseline = sum(not run.changed_from_baseline for run in calculated)
    assert baseline == 4
    assert len(calculated) - baseline == 4


@pytest.mark.parametrize(
    "year, region, second_family, reform, count_adults",
    [
        (2015, "NORTH_EAST", False, REFORM, 2),
        (2019, "WALES", True, None, 2),
        (2023, "NORTHERN_IRELAND", False, REFORM, 1),
        (2026, "SCOTLAND", False, None, 2),
        (2026, "LONDON", True, REFORM, 3),
    ],
)
def test_the_results_are_the_same_to_the_bit(
    year, region, second_family, reform, count_adults
):
    # Pay at the personal allowance, none, a penny, and a negative amount,
    # which does not count as working.
    pays = [(28_000, 0), (12_570, 9_000), (0, 0), (0.01, 60_000), (-500, 125_140)]
    situation = homes(year, *pays, region=region, second_family=second_family)
    wages = np.tile([18_000.0, 11_000.0, 0.0], len(pays))
    now, before = (
        gain(Simulation(situation=situation, reform=reform), year)
        for gain in (
            lambda *args: p.calculate_gain_to_work(
                *args, count_adults=count_adults, imputed_wages=wages
            ),
            lambda *args: calculated_every_time(*args, count_adults, wages),
        )
    )
    pd.testing.assert_frame_equal(now[before.columns], before, check_exact=True)


def test_the_simulation_is_left_as_it_was():
    simulation = Simulation(situation=homes(2025, (28_000, 0), (0, 0)))
    before = {
        name: simulation.calculate(name, 2025).copy()
        for name in ("employment_income", NET_INCOME)
    }
    p.calculate_gain_to_work(simulation, 2025, count_adults=2)
    for name, values in before.items():
        np.testing.assert_array_equal(simulation.calculate(name, 2025), values)
