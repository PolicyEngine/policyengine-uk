"""Compare results by identity in fresh Python processes."""

import os
import subprocess
import sys
from textwrap import dedent


def run_in_fresh_process(source, *, shuffled):
    threads = "4" if shuffled else "1"
    env = dict(
        os.environ,
        PYTHONHASHSEED="47" if shuffled else "0",
        OMP_NUM_THREADS=threads,
        OPENBLAS_NUM_THREADS=threads,
        NUMEXPR_NUM_THREADS=threads,
    )
    return subprocess.check_output(
        [sys.executable, "-c", dedent(source), str(int(shuffled))],
        env=env,
        text=True,
    ).splitlines()


def test_equal_incomes_keep_the_older_person_as_higher_earner():
    source = """
        import sys

        import numpy as np

        from policyengine_uk import Simulation

        ages = {"older": 40, "younger": 30}
        order = list(ages)
        shuffled = sys.argv[1] == "1"
        years = (2025, 2026, 2027)
        simulation = Simulation(
            situation={
                "people": {
                    name: {
                        "age": {year: ages[name] for year in years},
                        "adjusted_net_income": {year: 70_000 for year in years},
                    }
                    for name in (reversed(order) if shuffled else order)
                },
                "benunits": {"unit": {"members": order}},
                "households": {"home": {"members": order}},
            }
        )
        system = simulation.tax_benefit_system
        system.reset_parameter_caches()
        if shuffled:
            for year in years:
                system.get_parameters_at_instant(str(year))
        by_name = np.argsort(simulation.persons.ids)
        for year in years:
            print(simulation.calculate("is_higher_earner", year)[by_name].tobytes().hex())
    """
    first = run_in_fresh_process(source, shuffled=False)
    second = run_in_fresh_process(source, shuffled=True)
    assert first == second == ["0100"] * 3


def test_legacy_pip_phase_in_keeps_each_persons_award_when_rows_move():
    source = """
        import sys

        import numpy as np
        import pandas as pd

        from policyengine_uk import Microsimulation
        from policyengine_uk.data import UKSingleYearDataset
        from policyengine_uk.scenarios.pip_reform import reform_pip_phase_in

        ids = np.arange(100) * 13 + 101
        person = pd.DataFrame({
            "person_id": ids,
            "person_benunit_id": ids,
            "person_household_id": ids,
            "age": 40,
            "pip_dl_category": "STANDARD",
        })
        benunit = pd.DataFrame({"benunit_id": ids})
        household = pd.DataFrame({
            "household_id": ids,
            "household_weight": 1.0,
            "region": "LONDON",
            "tenure_type": "OWNED_OUTRIGHT",
            "council_tax": 0.0,
            "rent": 0.0,
        })
        shuffled = sys.argv[1] == "1"
        if shuffled:
            person = person.sample(frac=1, random_state=21)
            benunit = benunit.sample(frac=1, random_state=43)
            household = household.sample(frac=1, random_state=58)
        dataset = UKSingleYearDataset(
            person=person, benunit=benunit, household=household, fiscal_year=2025
        )
        before = np.random.get_state()
        simulation = Microsimulation(dataset=dataset, scenario=reform_pip_phase_in)
        after = np.random.get_state()
        assert before[0] == after[0]
        np.testing.assert_array_equal(before[1], after[1])
        assert before[2:] == after[2:]
        system = simulation.tax_benefit_system
        system.reset_parameter_caches()
        years = (2025, 2026, 2027)
        if shuffled:
            for year in years:
                system.get_parameters_at_instant(str(year))
        by_id = np.argsort(simulation.persons.ids)
        for year in years:
            awards = simulation.calculate("pip", year, unweighted=True)[by_id]
            assert (awards > 0).any()
            assert (awards == 0).any() == (year > 2025)
            print(awards.tobytes().hex())
    """
    first = run_in_fresh_process(source, shuffled=False)
    second = run_in_fresh_process(source, shuffled=True)
    assert len(first) == len(second) == 3
    assert first == second


def test_equal_incomes_and_ages_choose_the_lowest_person_id():
    from policyengine_uk import Simulation

    ids = ("a", "b")
    results = []
    for order in (ids, ids[::-1]):
        simulation = Simulation(
            situation={
                "people": {
                    name: {"age": {2025: 40}, "adjusted_net_income": {2025: 70_000}}
                    for name in order
                },
                "benunits": {"unit": {"members": list(ids)}},
                "households": {"home": {"members": list(ids)}},
            }
        )
        flags = simulation.calculate("is_higher_earner", 2025)
        results.append(dict(zip(simulation.persons.ids, flags, strict=True)))
    assert results == [{"a": True, "b": False}] * 2


def test_legacy_pip_phase_in_preserves_situation_awards_by_id():
    from policyengine_uk import Simulation
    from policyengine_uk.scenarios.pip_reform import reform_pip_phase_in

    ids = tuple(f"p{i:02}" for i in range(7))
    years = tuple(range(2025, 2030))
    zero_awards = []
    for order in (ids, ids[::-1]):
        simulation = Simulation(
            situation={
                "people": {
                    name: {
                        "age": dict.fromkeys(years, 40),
                        "pip": dict.fromkeys(years, 1000),
                    }
                    for name in order
                },
                "benunits": {f"unit-{name}": {"members": [name]} for name in ids},
                "households": {f"home-{name}": {"members": [name]} for name in ids},
            },
            scenario=reform_pip_phase_in,
        )
        zero_awards.append(
            [
                {
                    name
                    for name, award in zip(
                        simulation.persons.ids,
                        simulation.calculate("pip", year),
                        strict=True,
                    )
                    if award == 0
                }
                for year in years
            ]
        )
    expected = [set(), {"p06"}, {"p06"}, {"p04", "p05", "p06"}, {"p04", "p05", "p06"}]
    assert zero_awards == [expected, expected]
