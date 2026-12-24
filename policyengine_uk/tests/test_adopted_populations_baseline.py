"""A simulation that takes another's populations compares them with a baseline
that holds the same people (#3250).

``Simulation.build_from_populations`` gives the simulation a new baseline: a copy
of its old one, with the old one's policy, on the populations it takes.

The amounts are for 2026-27. Employer NI is 15% above £5,000, so pay of £20,000,
£30,000 and £40,000 costs an employer £22,250, £33,750 and £45,250. At a 16% rate,
pay that keeps the cost C is (C + 800) / 1.16. Income tax on £30,000 is 20% of
£30,000 less the £12,570 allowance, £3,486.
"""

import numpy as np
import pandas as pd
import pytest
from policyengine_core.periods import YEAR as PERIOD_YEAR
from policyengine_core.reforms import Reform
from policyengine_core.variables import Variable

from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.entities import Person

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

YEAR = 2026
RATE_RISE = {
    "gov.hmrc.national_insurance.class_1.employer_scale[1].rate": {"2026": 0.16}
}
PAY = [20_000, 30_000, 40_000]
COST = [22_250, 33_750, 45_250]
PAY_AT_16_PERCENT = [19_870.69, 29_784.48, 39_698.28]


def workers(pay, first_id=1, **kwargs):
    """A single person aged 40 in a household of their own for each amount."""
    ids = np.arange(first_id, first_id + len(pay))
    return Simulation(
        dataset=UKSingleYearDataset(
            person=pd.DataFrame(
                {
                    "person_id": ids,
                    "person_benunit_id": ids,
                    "person_household_id": ids,
                    "age": 40,
                    "employment_income": np.array(pay, dtype=float),
                }
            ),
            benunit=pd.DataFrame({"benunit_id": ids}),
            household=pd.DataFrame(
                {
                    "household_id": ids,
                    "household_weight": 1.0,
                    "region": "LONDON",
                    "tenure_type": "OWNED_OUTRIGHT",
                    "rent": 0.0,
                    "council_tax": 0.0,
                }
            ),
            fiscal_year=YEAR,
        ),
        **kwargs,
    )


def values(simulation, variable):
    return np.asarray(simulation.calculate(variable, YEAR), dtype=float)


def pay(simulation):
    return values(simulation, "employment_income")


def household_ids(simulation):
    return np.asarray(simulation.populations["household"].ids).tolist()


def test_comparisons_match_the_simulation_the_populations_came_from():
    donor = workers(PAY)
    recipient = workers([25_000, 35_000], first_id=11)
    recipient.build_from_populations(donor.populations)
    for simulation in (donor, recipient):
        np.testing.assert_allclose(
            values(simulation, "baseline_employer_cost"), COST, atol=0.01
        )
        for change in ("relative_income_change", "relative_wage_change"):
            np.testing.assert_allclose(values(simulation, change), [0, 0, 0], atol=1e-5)


def test_a_reform_is_compared_with_current_law_for_the_people_taken():
    donor = workers(PAY)
    recipient = workers([25_000, 35_000], first_id=11, reform=RATE_RISE)
    recipient.build_from_populations(donor.populations)
    np.testing.assert_allclose(pay(recipient.baseline), PAY, atol=0.01)
    np.testing.assert_allclose(pay(recipient), PAY_AT_16_PERCENT, atol=0.01)
    np.testing.assert_allclose(
        values(recipient, "baseline_employer_cost"), COST, atol=0.01
    )
    # The baseline's own baseline holds them too.
    assert household_ids(recipient.baseline.baseline) == [1, 2, 3]


def test_the_same_number_of_other_households_is_replaced():
    # One household each: the sizes match, but not the people.
    donor = workers([30_000], first_id=1)
    recipient = workers([40_000], first_id=2)
    recipient.build_from_populations(donor.populations)
    assert household_ids(recipient.baseline) == [1]
    assert pay(recipient.baseline).tolist() == [30_000]
    # A subsample needs the same households in both.
    recipient.subsample(n=1, seed=0, time_period=YEAR)
    assert household_ids(recipient) == household_ids(recipient.baseline) == [1]


def test_the_old_baseline_is_left_as_it_was():
    # A clone shares its original's baseline, and keeps the old populations.
    donor = workers(PAY)
    recipient = workers([25_000], first_id=11, reform=RATE_RISE)
    clone, old = recipient.clone(), recipient.baseline
    assert clone.baseline is old
    recipient.build_from_populations(donor.populations)
    assert recipient.baseline is not old
    assert clone.baseline is old
    assert household_ids(old) == household_ids(old.baseline) == [11]
    assert pay(clone.baseline).tolist() == [25_000]
    # An input set on the new baseline does not reach the donor.
    recipient.baseline.set_input("employment_income", YEAR, [1, 2, 3])
    assert pay(donor).tolist() == PAY


def test_branches_of_the_old_populations_are_dropped():
    donor = workers(PAY)
    recipient = workers([25_000], first_id=11)
    old = recipient.get_branch("kept")
    recipient.build_from_populations(donor.populations)
    new = recipient.get_branch("kept")
    assert new is not old
    assert pay(new).tolist() == PAY


def test_a_reformed_baseline_keeps_its_reform():
    donor = workers(PAY)
    recipient = workers([25_000], first_id=11, reform=RATE_RISE)
    recipient.baseline = workers([25_000], first_id=11, reform=RATE_RISE)
    recipient.build_from_populations(donor.populations)
    np.testing.assert_allclose(pay(recipient.baseline), PAY_AT_16_PERCENT, atol=0.01)
    np.testing.assert_allclose(pay(recipient.baseline.baseline), PAY, atol=0.01)


def test_the_donors_reform_does_not_reach_the_baseline():
    class NeutraliseIncomeTax(Reform):
        def apply(self):
            self.neutralize_variable("income_tax")

    donor = workers([30_000], reform=NeutraliseIncomeTax)
    assert values(donor, "income_tax").tolist() == [0]
    recipient = workers([25_000, 35_000], first_id=11)
    recipient.build_from_populations(donor.populations)
    np.testing.assert_allclose(
        values(recipient.baseline, "income_tax"), [3_486], atol=0.01
    )


def test_a_branch_and_its_baseline_read_the_inputs_of_a_named_branch():
    higher = workers([30_000]).get_branch("higher")
    higher.set_input("employment_income_before_lsr", YEAR, [40_000])
    parent = workers([25_000, 35_000], first_id=11)
    recipient = parent.get_branch("higher")
    recipient.build_from_populations(higher.populations)
    assert pay(recipient).tolist() == pay(recipient.baseline).tolist() == [40_000]
    # The simulation the branch was made from keeps its people.
    assert household_ids(parent) == household_ids(parent.baseline) == [11, 12]


@pytest.mark.parametrize("own", [True, False])
def test_baselines_that_name_each_other_take_the_populations(own):
    # The baseline is its own baseline, or has the simulation as its baseline.
    donor = workers([30_000])
    recipient = workers([25_000, 35_000], first_id=11, reform=RATE_RISE)
    old = recipient.baseline
    old.baseline = old if own else recipient
    recipient.build_from_populations(donor.populations)
    assert recipient.baseline is not old
    assert recipient.baseline.baseline is (recipient.baseline if own else recipient)
    assert household_ids(old) == [11, 12]
    assert household_ids(recipient.baseline) == [1]
    before_response = values(recipient.baseline, "employment_income_before_lsr")
    assert before_response.tolist() == [30_000]


def test_a_baseline_with_a_variable_of_its_own_takes_the_populations():
    class made_up_amount(Variable):
        value_type = float
        entity = Person
        definition_period = PERIOD_YEAR
        label = "Made-up amount"

        def formula(person, period):
            return 2 * person("employment_income", period)

    class AddVariable(Reform):
        def apply(self):
            self.add_variable(made_up_amount)

    donor = workers([30_000])
    recipient = workers([25_000, 35_000], first_id=11)
    recipient.baseline = workers([25_000, 35_000], first_id=11, reform=AddVariable)
    recipient.build_from_populations(donor.populations)
    assert household_ids(recipient) == household_ids(recipient.baseline) == [1]
    assert values(recipient.baseline, "made_up_amount").tolist() == [60_000]
    assert recipient.input_variables == recipient.baseline.input_variables


def test_the_simulation_and_its_baselines_share_one_dataset():
    donor = workers(PAY)
    recipient = workers([25_000], first_id=11, reform=RATE_RISE)
    recipient.build_from_populations(donor.populations)
    assert recipient.dataset is not donor.dataset
    assert recipient.baseline.dataset is recipient.dataset
    assert recipient.baseline.baseline.dataset is recipient.dataset
    exported = UKSingleYearDataset.from_simulation(recipient.baseline, YEAR)
    assert exported.household["household_id"].tolist() == [1, 2, 3]
