"""A household subset reads current law from its own copy of the baseline.

A subset of a simulation (utils.household_subset) holds other people than the
simulation, so it cannot read the simulation's current law. It makes a branch
of the baseline holding the same households when something first reads it.
That relies on policyengine-core's private record of where current-law values
come from (``_CurrentLawSource``), so core_approval_tests.txt lists this file:
a core version that changes the record fails here before it is pinned.
"""

import numpy as np
import pytest
from policyengine_core.simulations.current_law_values import (
    export_current_law_values,
)

from policyengine_uk import Simulation
from policyengine_uk.tests.test_household_subset import (
    COUPLE,
    EMPLOYED,
    NO_CHOICE,
    situation,
)
from policyengine_uk.tests.test_uc_tax_free_childcare_choice import (
    DEDUCTION,
    TAPER_CUT,
    couple_with_childcare,
)
from policyengine_uk.tests.test_uc_tax_free_childcare_choice import (
    YEAR as CHILDCARE_YEAR,
)
from policyengine_uk.tests.test_uc_tax_free_childcare_choice import (
    situation as childcare_situation,
)
from policyengine_uk.utils.household_subset import household_subset


@pytest.mark.parametrize("copies", [1, 3])
def test_a_subset_copies_current_law_when_it_is_first_read(copies):
    simulation = Simulation(
        situation=situation([NO_CHOICE, COUPLE, EMPLOYED], 2026),
        reform={
            "gov.hmrc.income_tax.allowances.personal_allowance.amount": {
                "2026-01-01.2100-12-31": 10_000
            }
        },
    )
    whole = simulation.baseline
    # The baseline compares with a baseline of its own, without which the
    # employer cost would be nil.
    expected = {
        name: np.asarray(whole.calculate(name, 2026))
        for name in ("income_tax", "baseline_employer_cost")
    }
    kept = np.array([False, True, True, False])
    assert expected["baseline_employer_cost"][kept].any()
    reformed = simulation.calculate("income_tax", 2026)
    assert (expected["income_tax"][kept] != reformed[kept]).any()
    with household_subset(simulation, "test", kept, copies=copies) as subset:
        case = subset.simulation.get_branch("case")
        assert case.compares_with_current_law
        case.calculate("income_tax", 2026)
        assert case.current_law_system is whole.tax_benefit_system
        assert "test" not in whole.branches
        current_law = case.current_law_simulation()
        assert current_law is whole.branches["test"]
        assert current_law is subset.simulation.baseline
        for name, values in expected.items():
            assert np.array_equal(
                current_law.calculate(name, 2026), np.tile(values[kept], copies)
            ), name
        clone = subset.simulation.clone()
        assert clone.current_law_simulation() is current_law
    assert "test" not in whole.branches
    assert not any(p._holders for p in current_law.populations.values())


@pytest.mark.parametrize("copies", [1, 3])
def test_a_clone_of_a_subset_keeps_the_subsets_current_law(copies):
    # The clone is made, and its pay changed, before anything reads current law.
    simulation = Simulation(
        situation=situation([NO_CHOICE, EMPLOYED], 2026),
        reform={
            "gov.hmrc.income_tax.allowances.personal_allowance.amount": {
                "2026-01-01.2100-12-31": 10_000
            }
        },
    )
    pay = np.asarray(simulation.calculate("employment_income", 2026))
    kept = np.array([False, True])
    assert pay[kept].all()
    with household_subset(simulation, "test", kept, copies=copies) as subset:
        clone = subset.simulation.clone()
        clone.set_input("employment_income", 2026, np.full(copies, 15_000.0))
        current_law = clone.current_law_simulation()
        assert np.array_equal(
            current_law.calculate("employment_income", 2026),
            np.tile(pay[kept], copies),
        )


@pytest.mark.parametrize("copies", [1, 3])
def test_simulations_that_are_each_others_baseline_have_one_subset_each(copies):
    first, second = (
        Simulation(situation=situation([NO_CHOICE, EMPLOYED], 2026)) for _ in range(2)
    )
    first.baseline, second.baseline = second, first
    kept = np.array([False, True])
    with household_subset(first, "test", kept, copies=copies) as subset:
        assert subset.simulation.baseline is second.branches["test"]
        assert subset.simulation.baseline.baseline is subset.simulation
    assert not first.branches and not second.branches


def test_copies_use_no_current_law_value_supplied_for_other_people():
    # Three copies of one couple are as many people as the three couples, so
    # the values supplied for the three would fit the copies' arrays. Of the
    # three, only the first couple's award carries no deductions.
    couples = childcare_situation(
        couple_with_childcare(58_000.0, name="new", **DEDUCTION),
        couple_with_childcare(40_000.0, name="existing", **DEDUCTION),
        couple_with_childcare(100_000.0, name="none", **DEDUCTION),
    )
    current_law = Simulation(situation=couples).current_law_simulation()
    simulation = Simulation(situation=couples, reform=TAPER_CUT)
    simulation.supply_current_law_values(
        export_current_law_values(current_law, CHILDCARE_YEAR)
    )
    people = simulation.populations["person"].count
    for position, carries in enumerate([False, True, True]):
        kept = np.repeat(np.arange(3) == position, people // 3)
        with household_subset(simulation, "test", kept, copies=3) as subset:
            branch = subset.simulation
            assert branch.populations["person"].count == people
            assert (
                branch.calculate("uc_award_carries_deductions", CHILDCARE_YEAR).tolist()
                == [carries] * 3
            )
