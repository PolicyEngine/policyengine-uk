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

import warnings

import numpy as np
import pytest

from policyengine_uk import Scenario, Simulation
from policyengine_uk.scenarios.uc_reform import (
    REBALANCING_YEARS,
    UCHealthElementOverrideWarning,
    add_universal_credit_reform,
)
from policyengine_uk.tests.stored_draw_fixtures import one_person_units_frame

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

YEAR = 2026
ACTIVE = "gov.dwp.universal_credit.rebalancing.active"
SHARE = "gov.dwp.universal_credit.rebalancing.new_claimant_share"
PROTECTED_AMOUNT = "gov.dwp.universal_credit.rebalancing.protected_health_element"
FORMULA_AMOUNT = "gov.dwp.universal_credit.elements.disabled.amount"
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
    """Survey-style data: single adults who all have limited capability, given
    for every year because the variable has a formula, which would replace it.
    ``draws`` is a stored draw, or a dict of one for each year it is given for."""
    capability = {
        year: np.ones(count, dtype=bool) for year in (2025, *REBALANCING_YEARS)
    }
    columns = {"uc_limited_capability_for_WRA": capability}
    if isinstance(draws, dict):
        columns[UC_DRAW] = {
            year: np.asarray(draw, dtype=np.float32) for year, draw in draws.items()
        }
    elif draws is not None:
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
    # The award adds the standard allowance of £424.90 (SI 2026/113 reg. 3(3)(a)).
    award = np.asarray(recipient.calculate("universal_credit", YEAR)) / 12
    np.testing.assert_allclose(award, [424.90 + amount], atol=0.01)
    # Every stored year is what a new simulation of these people pays.
    assert_same_elements(recipient, claimant(recipients))
    assert_same_elements(recipient.baseline, claimant())


@pytest.mark.parametrize(
    "donors, recipients, amount",
    [
        ({PROTECTED_AMOUNT: 500}, None, PROTECTED),
        (None, {PROTECTED_AMOUNT: 500}, 500),
    ],
)
def test_each_simulation_pays_the_amount_of_its_own_reform(donors, recipients, amount):
    # Both have the rebalancing on, and one of them has another amount.
    recipient = claimant(recipients, age=50, disabled=False)
    recipient.build_from_populations(claimant(donors).populations)
    np.testing.assert_allclose(monthly(recipient), [amount], atol=0.01)
    np.testing.assert_allclose(monthly(recipient.baseline), [PROTECTED], atol=0.01)


def test_an_amount_the_other_simulation_stored_after_its_build_is_not_kept():
    # Its elements are at £500 a month, and nothing marks it as reformed.
    donor = claimant()
    Scenario(parameter_changes={PROTECTED_AMOUNT: 500}).apply(donor)
    add_universal_credit_reform(donor)
    np.testing.assert_allclose(monthly(donor), [500], atol=0.01)
    recipient = claimant(age=50, disabled=False)
    recipient.build_from_populations(donor.populations)
    for simulation in (recipient, recipient.baseline):
        np.testing.assert_allclose(monthly(simulation), [PROTECTED], atol=0.01)


def test_a_change_the_other_simulation_has_not_yet_worked_out_is_taken():
    donor = claimant()
    donor.set_input(STATUS, YEAR, [True])
    recipient = claimant(age=50, disabled=False)
    recipient.build_from_populations(donor.populations)
    for simulation in (recipient, recipient.baseline, donor):
        np.testing.assert_allclose(monthly(simulation), [NEW_CLAIMANT], atol=0.01)


def test_a_formula_amount_set_to_nil_later_does_not_take_the_element_away():
    # A reform to this parameter after the build does not reach the stored years
    # (the model warns about it), so it does not reach a year worked out later.
    recipient = claimant(age=50, disabled=False)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UCHealthElementOverrideWarning)
        Scenario(parameter_changes={FORMULA_AMOUNT: 0}).apply(recipient)
    recipient.build_from_populations(claimant(OFF).populations)
    np.testing.assert_allclose(monthly(recipient), [PROTECTED], atol=0.01)
    np.testing.assert_allclose(
        recipient.calculate("universal_credit", YEAR) / 12, [854.70], atol=0.01
    )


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


@pytest.mark.parametrize("donors", [OFF, None])
def test_a_stored_draw_is_compared_with_the_share_of_the_simulation_that_takes_it(
    donors,
):
    # Shares are 11% in current law in 2026-27 and 60% in the reform. With the
    # rebalancing on, the donor drew statuses at 11%.
    donor = data(donors, count=3, draws=[0.05, 0.5, 0.95])
    recipient = data({SHARE: 0.6}, count=1, first_id=11)
    recipient.build_from_populations(donor.populations)
    np.testing.assert_allclose(
        monthly(recipient), [NEW_CLAIMANT, NEW_CLAIMANT, PROTECTED], atol=0.01
    )
    np.testing.assert_allclose(
        monthly(recipient.baseline), [NEW_CLAIMANT, PROTECTED, PROTECTED], atol=0.01
    )


def test_a_status_a_caller_supplied_is_kept_whatever_the_draw():
    donor = data(count=3, draws=[0.05, 0.5, 0.95])
    donor.set_input(STATUS, YEAR, [False, True, False])
    recipient = data({SHARE: 0.6}, count=1, first_id=11)
    recipient.build_from_populations(donor.populations)
    for simulation in (recipient, recipient.baseline):
        np.testing.assert_allclose(
            monthly(simulation), [PROTECTED, NEW_CLAIMANT, PROTECTED], atol=0.01
        )


def test_a_status_changed_on_the_other_baseline_alone_is_not_used():
    # The donor's baseline drew a status for each person when it was built, and
    # its own baseline is a copy of it. A caller then changes one year's on the
    # first of the two only. The copy still has the draw.
    donor, new = data(OFF, count=3), data(count=3)
    drawn = np.asarray(new.calculate(STATUS, YEAR), dtype=bool)
    donor.baseline.set_input(STATUS, YEAR, ~drawn)
    recipient = data(count=1, first_id=11)
    recipient.build_from_populations(donor.populations)
    for simulation in (recipient, recipient.baseline):
        np.testing.assert_array_equal(simulation.calculate(STATUS, YEAR), drawn)
        assert_same_elements(simulation, new)

    # Without the copy, nothing has the draw for that year.
    donor.baseline.baseline = None
    recipient = data(count=1, first_id=11)
    with pytest.raises(ValueError, match="off in 2026, when"):
        recipient.build_from_populations(donor.populations)


def test_a_refusal_leaves_the_other_simulation_as_it_was():
    # The stored draw starts in 2029, so nothing gives a status before that.
    donor = data(OFF, count=3, draws={2029: [0.05, 0.5, 0.95]})
    donor.baseline = None
    assert donor.get_array(UC_DRAW, 2030) is None
    recipient = data(count=1, first_id=11)
    with pytest.raises(ValueError, match="off in 2026, 2027, 2028, when"):
        recipient.build_from_populations(donor.populations)
    assert donor.get_array(UC_DRAW, 2030) is None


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
