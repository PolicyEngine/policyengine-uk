"""An entry for one household leaves Healthy Start in the others alone.

Rests on pull request #3387, which limits an input's effect to the household
that has the entry.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
YEAR = 2026
# 52 x 4.65 for each child of one, and 20 x 4.65 more for a pregnant parent.
MODELLED = [241.80, 334.80, 241.80, 334.80, 241.80]


def household_awards(entries=None):
    """Awards of five households, with entries as {(entity, number): inputs}."""
    entries = entries or {}
    situation = {"people": {}, "benunits": {}, "households": {}}
    for i in range(5):
        members = [f"parent_{i}", f"child_{i}"]
        situation["people"][members[0]] = {
            "age": {YEAR: 30},
            "healthy_start_pregnancy_paid_weeks": {YEAR: 20 * (i % 2)},
            **entries.get(("parent", i), {}),
        }
        situation["people"][members[1]] = {
            "age": {YEAR: 1},
            **entries.get(("child", i), {}),
        }
        situation["benunits"][f"benunit_{i}"] = {
            "members": members,
            "universal_credit": {YEAR: 1_000},
            **entries.get(("benunit", i), {}),
        }
        situation["households"][f"household_{i}"] = {
            "members": members,
            "region": {YEAR: "LONDON"},
        }
    simulation = Simulation(situation=situation)
    amounts = np.asarray(simulation.calculate("healthy_start_vouchers", YEAR))
    return amounts.reshape(5, 2).sum(axis=1)


def test_with_no_entry_every_household_gets_its_amount():
    np.testing.assert_allclose(household_awards(), MODELLED, atol=0.01)


@pytest.mark.parametrize("claims, third", [(False, 0), (True, 241.80)])
def test_a_claim_flag_counts_for_its_own_household_only(claims, third):
    awards = household_awards(
        {("benunit", 2): {"would_claim_healthy_start": {YEAR: claims}}}
    )
    expected = [*MODELLED[:2], third, *MODELLED[3:]]
    np.testing.assert_allclose(awards, expected, atol=0.01)


@pytest.mark.parametrize("supplied", [0, 100])
def test_a_supplied_amount_counts_for_its_own_household_only(supplied):
    awards = household_awards(
        {("child", 2): {"healthy_start_vouchers": {YEAR: supplied}}}
    )
    expected = [*MODELLED[:2], supplied, *MODELLED[3:]]
    np.testing.assert_allclose(awards, expected, atol=0.01)
