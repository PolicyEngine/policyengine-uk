"""A simulation that takes another's populations pays the Universal Credit health
element of its own policy when only one of them has the rebalancing on (#3265).

The rebalancing stores each benefit unit's element when a simulation is built, for
the years it is switched on in. So a simulation that takes populations must drop
the stored elements of years it has it off in, and work out those of years the
other simulation had it off in.

The monthly amounts are for 2026-27. A protected claimant gets £429.80 (SI 2026/113
reg. 3(3)(b)) and a new claimant £217.26 (Universal Credit Act 2025 s. 2). With the
rebalancing off, the model pays everyone the 2025-26 amount raised by September 2025
CPI: £423.27 x 1.038 = £439.35.
"""

import numpy as np
import pytest

from policyengine_uk import Scenario, Simulation
from policyengine_uk.scenarios.uc_reform import REBALANCING_YEARS
from policyengine_uk.tests.stored_draw_fixtures import one_person_units_frame

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

YEAR = 2026
ACTIVE = "gov.dwp.universal_credit.rebalancing.active"
SHARE = "gov.dwp.universal_credit.rebalancing.new_claimant_share"
ELEMENT = "uc_LCWRA_element"
STATUS = "uc_receives_new_claimant_health_element"
UC_DRAW = "uc_new_claimant_health_element_draw"
DISABLED = "is_disabled_for_benefits"

PROTECTED = 429.80
NEW_CLAIMANT = 217.26
NO_REBALANCING = 439.35

OFF = {ACTIVE: False}
# On in 2027-28 only, of the first three years.
MIXED = {ACTIVE: {"2026": False, "2027": True, "2028": False}}


def scenario(changes):
    return Scenario(parameter_changes=changes) if changes else None


def claimant(changes=None, age=40, disabled=True, **benunit):
    return Simulation(
        situation={
            "people": {"adult": {"age": {2025: age}, DISABLED: {2025: disabled}}},
            "benunits": {"benunit": {"members": ["adult"], **benunit}},
            "households": {"household": {"members": ["adult"]}},
        },
        scenario=scenario(changes),
    )


def data(changes=None, count=200, draws=None, first_id=1):
    """Survey-style data: single adults who all have limited capability."""
    columns = {"uc_limited_capability_for_WRA": np.ones(count, dtype=bool)}
    if draws is not None:
        columns[UC_DRAW] = np.asarray(draws, dtype=np.float32)
    ids = np.arange(first_id, first_id + count)
    return Simulation(
        dataset=one_person_units_frame(count=count, columns=columns, ids=ids),
        scenario=scenario(changes),
    )


def monthly(simulation, year=YEAR):
    return np.asarray(simulation.calculate(ELEMENT, year), dtype=float) / 12


def assert_same_elements(simulation, new):
    for year in REBALANCING_YEARS:
        np.testing.assert_allclose(
            monthly(simulation, year), monthly(new, year), atol=0.001, err_msg=str(year)
        )


@pytest.mark.parametrize(
    "donors, recipients, amount",
    [
        (OFF, None, PROTECTED),
        (None, OFF, NO_REBALANCING),
        # Only the recipient's baseline, which is current law, has it on.
        (OFF, OFF, NO_REBALANCING),
        (MIXED, None, PROTECTED),
        (None, MIXED, NO_REBALANCING),
    ],
)
def test_each_simulation_pays_the_element_of_its_own_policy(donors, recipients, amount):
    donor = claimant(donors)
    recipient = claimant(recipients, age=50, disabled=False)
    recipient.build_from_populations(donor.populations)
    np.testing.assert_allclose(monthly(recipient), [amount], atol=0.01)
    np.testing.assert_allclose(monthly(recipient.baseline), [PROTECTED], atol=0.01)
    # Every stored year is what a new simulation of these people pays.
    assert_same_elements(recipient, claimant(recipients))
    assert_same_elements(recipient.baseline, claimant())


def test_a_new_claimant_the_situation_names_gets_the_new_claimant_amount():
    donor = claimant(OFF, **{STATUS: {YEAR: True}})
    recipient = claimant(age=50, disabled=False)
    recipient.build_from_populations(donor.populations)
    np.testing.assert_allclose(monthly(recipient), [NEW_CLAIMANT], atol=0.01)


def test_an_input_set_after_taking_the_populations_reaches_the_element():
    recipient = claimant(age=50)
    recipient.build_from_populations(claimant(OFF, disabled=False).populations)
    np.testing.assert_array_equal(monthly(recipient), [0])
    recipient.set_input(DISABLED, 2025, [True])
    np.testing.assert_allclose(monthly(recipient), [PROTECTED], atol=0.01)


@pytest.mark.parametrize("donors, recipients", [(OFF, None), (None, OFF)])
def test_an_element_a_caller_entered_stays(donors, recipients):
    donor = claimant(donors)
    donor.set_input(ELEMENT, YEAR, [3_000])
    recipient = claimant(recipients, age=50, disabled=False)
    recipient.build_from_populations(donor.populations)
    np.testing.assert_allclose(monthly(recipient), [250])


def test_data_keeps_the_new_claimants_a_new_simulation_would_have():
    # The rebalancing is off in the donor, so only its baseline drew them.
    donor, new = data(OFF), data()
    recipient = data(count=3, first_id=1_001)
    recipient.build_from_populations(donor.populations)
    for simulation in (recipient, recipient.baseline):
        for year in REBALANCING_YEARS:
            status = np.asarray(simulation.calculate(STATUS, year), dtype=bool)
            np.testing.assert_array_equal(status, new.calculate(STATUS, year))
            assert 0 < status.sum() < len(status)
        assert_same_elements(simulation, new)
    status = np.asarray(recipient.calculate(STATUS, YEAR), dtype=bool)
    np.testing.assert_allclose(
        monthly(recipient), np.where(status, NEW_CLAIMANT, PROTECTED), atol=0.01
    )


def test_a_stored_draw_is_compared_with_the_share_of_the_simulation_that_takes_it():
    # Shares are 11% in current law in 2026-27 and 60% in the reform.
    donor = data(OFF, count=3, draws=[0.05, 0.5, 0.95])
    recipient = data({SHARE: 0.6}, count=1, first_id=11)
    recipient.build_from_populations(donor.populations)
    np.testing.assert_allclose(
        monthly(recipient), [NEW_CLAIMANT, NEW_CLAIMANT, PROTECTED], atol=0.01
    )
    np.testing.assert_allclose(
        monthly(recipient.baseline), [NEW_CLAIMANT, PROTECTED, PROTECTED], atol=0.01
    )


@pytest.mark.parametrize("recipients", [None, OFF])
def test_data_whose_new_claimants_nothing_records_is_refused(recipients):
    # With OFF, only the recipient's baseline needs them.
    donor = data(OFF, count=3)
    donor.baseline = None
    recipient = data(recipients, count=1, first_id=11)
    populations, baseline = recipient.populations, recipient.baseline
    with pytest.raises(ValueError, match="which benefit units are new claimants"):
        recipient.build_from_populations(donor.populations)
    # Nothing changed.
    assert recipient.populations is populations
    assert recipient.baseline is baseline

    for year in REBALANCING_YEARS:
        donor.set_input(STATUS, year, [True, False, False])
    recipient.build_from_populations(donor.populations)
    np.testing.assert_allclose(
        monthly(recipient.baseline), [NEW_CLAIMANT, PROTECTED, PROTECTED], atol=0.01
    )
