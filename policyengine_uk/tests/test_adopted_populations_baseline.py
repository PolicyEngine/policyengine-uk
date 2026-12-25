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
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st
from policyengine_core.parameters import ParameterNode
from policyengine_core.periods import YEAR as PERIOD_YEAR
from policyengine_core.reforms import Reform
from policyengine_core.simulations import Simulation as CoreSimulation
from policyengine_core.variables import Variable

from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.entities import Person
from policyengine_uk.utils.household_subset import household_subset
from policyengine_uk.utils.state_pension import SPLIT_INPUTS

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

YEAR = 2026
RATE_RISE = {
    "gov.hmrc.national_insurance.class_1.employer_scale[1].rate": {"2026": 0.16}
}
PAY = [20_000, 30_000, 40_000]
COST = [22_250, 33_750, 45_250]
PAY_AT_16_PERCENT = [19_870.69, 29_784.48, 39_698.28]


def workers(pay, first_id=1, columns=None, **kwargs):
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
                    **(columns or {}),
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


def owners(simulation):
    """The simulation that each population and each of its holders names."""
    return {
        id(owner)
        for population in simulation.populations.values()
        for owner in (
            population.simulation,
            *(holder.simulation for holder in population._holders.values()),
        )
    }


def chain(simulation):
    """A simulation, its baseline, that one's baseline, and so on."""
    found = []
    while simulation is not None and simulation not in found:
        found.append(simulation)
        simulation = simulation.baseline
    return found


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


def test_a_simulation_can_take_its_own_baselines_populations():
    simulation = workers(PAY, reform=RATE_RISE)
    old = simulation.baseline
    old.set_input("employment_income_before_lsr", YEAR, [30_000] * 3)
    simulation.build_from_populations(old.populations)
    assert simulation.baseline is not old
    assert pay(simulation.baseline).tolist() == pay(old).tolist() == [30_000] * 3
    np.testing.assert_allclose(pay(simulation), [29_784.48] * 3, atol=0.01)
    for each in (simulation, simulation.baseline, old):
        assert owners(each) == {id(each)}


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


def test_a_core_baseline_is_refused_before_anything_changes():
    # Core's own build would take the donor's populations from it.
    donor = workers([30_000])
    recipient = workers([25_000], first_id=11)
    core = CoreSimulation(
        tax_benefit_system=CountryTaxBenefitSystem(),
        situation={
            "people": {"person": {"age": {YEAR: 40}}},
            "benunits": {"benunit": {"members": ["person"]}},
            "households": {"household": {"members": ["person"]}},
        },
    )
    recipient.baseline = core
    before = recipient.__dict__.copy()
    with pytest.raises(ValueError, match="policyengine-core simulation"):
        recipient.build_from_populations(donor.populations)
    assert all(recipient.__dict__[name] is before[name] for name in before)
    assert recipient.baseline is core
    for simulation in (donor, recipient, core):
        assert owners(simulation) == {id(simulation)}
    assert pay(donor).tolist() == [30_000]
    # Without that baseline the transfer works, and there is none to rebuild.
    recipient.baseline = None
    recipient.build_from_populations(donor.populations)
    assert recipient.baseline is None
    assert pay(recipient).tolist() == [30_000]
    assert owners(donor) == {id(donor)}


def test_a_household_subset_as_baseline_is_refused():
    donor = workers([30_000])
    recipient = workers([25_000], first_id=11)
    whole = workers([25_000, 35_000], first_id=11)
    with household_subset(whole, "first", np.array([True, False])) as subset:
        recipient.baseline = subset.simulation
        with pytest.raises(ValueError, match="household subset"):
            recipient.build_from_populations(donor.populations)
        assert recipient.baseline is subset.simulation
    assert household_ids(recipient) == [11]


def switched_off(name, how):
    """A reform that removes, neutralizes or abolishes a variable."""

    class SwitchOff(Reform):
        def apply(self):
            if how == "removed":
                del self.variables[name]
            elif how == "neutralized":
                self.neutralize_variable(name)
            else:
                data = {name: {"values": {f"{YEAR}-01-01": True}}}
                node = ParameterNode("gov.abolitions", data=data)
                self.parameters.gov.add_child("abolitions", node)

    return SwitchOff


@pytest.mark.parametrize("how", ["removed", "neutralized", "abolished"])
@pytest.mark.parametrize("name", SPLIT_INPUTS)
def test_a_baseline_without_a_pension_split_variable_takes_the_populations(name, how):
    # The baseline's file leaves the whole split out, and the simulation's keeps
    # it, around the same tables.
    donor = workers(
        [0],
        columns={
            "age": 70,
            "gender": "MALE",
            "months_since_last_birthday": 0,
            "state_pension_reported": 8_320.0,
            "state_pension_flat_share": 0.5,
            "state_pension_addon_weekly_base": 10.0,
            "state_pension_split_type": "NEW",
        },
    )
    recipient = workers([25_000, 35_000], first_id=11)
    recipient.baseline = workers(
        [25_000, 35_000], first_id=11, reform=switched_off(name, how)
    )
    recipient.build_from_populations(donor.populations)
    assert [household_ids(each) for each in chain(recipient)] == [[1]] * 4
    for simulation, kept in zip(chain(recipient), (True, False, True, True)):
        single = simulation.dataset[YEAR]
        assert single.tables[0] is recipient.dataset[YEAR].tables[0]
        columns = single._person_for_export()
        assert [split in columns for split in SPLIT_INPUTS] == [kept] * 3
        assert values(simulation, "state_pension_reported").tolist() == [8_320]
    assert owners(donor) == {id(donor)}


COMPARED = (
    "employment_income",
    "baseline_employer_cost",
    "income_tax",
    "national_insurance",
    "household_net_income",
    "relative_income_change",
    "relative_wage_change",
)
WAGES = st.lists(
    st.sampled_from([0, 5_000, 12_570, 30_000, 60_000]), min_size=1, max_size=3
)
TAX_RISE = {"gov.hmrc.income_tax.rates.uk[0].rate": {"2026": 0.25}}


@settings(
    max_examples=6,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
)
@example(PAY, [25_000], RATE_RISE, TAX_RISE, 2, 45_000)
@example([30_000], [40_000], None, RATE_RISE, 2, None)
@example([30_000, 0], [40_000, 0], TAX_RISE, None, 0, None)
@given(
    taken=WAGES,
    replaced=WAGES,
    own=st.sampled_from([None, RATE_RISE, TAX_RISE]),
    donors=st.sampled_from([None, RATE_RISE, TAX_RISE]),
    baselines=st.sampled_from([0, 1, 2]),
    later=st.sampled_from([None, 0, 45_000]),
)
def test_a_simulation_and_its_baselines_answer_as_when_built_on_the_same_facts(
    taken, replaced, own, donors, baselines, later
):
    """For the wages and reforms drawn here, with no baseline, with the one the
    simulation was built with, or with a reformed one: after a transfer, the
    simulation and each of its baselines give what those of a new simulation of
    the donor's facts give."""

    def built(wages, first_id, reform):
        simulation = workers(wages, first_id=first_id, reform=reform)
        if baselines == 0:
            simulation.baseline = None
        elif baselines == 2:
            simulation.baseline = workers(wages, first_id=first_id, reform=TAX_RISE)
        return simulation

    donor = workers(taken, reform=donors)
    before = [pay(each).tolist() for each in chain(donor)]
    recipient = built(replaced, 11, own)
    for each in chain(recipient):
        pay(each)
    if later is None:
        fresh = built(taken, 1, own)
    else:
        # Set on the donor alone, so it reaches every new baseline.
        donor.set_input("employment_income_before_lsr", YEAR, [later] * len(taken))
        before[0] = pay(donor).tolist()
        fresh = built([later] * len(taken), 1, own)
    old = chain(recipient)[1:]
    recipient.build_from_populations(donor.populations)

    assert len(chain(recipient)) == len(chain(fresh))
    for each, expected in zip(chain(recipient), chain(fresh)):
        assert owners(each) == {id(each)}
        assert household_ids(each) == household_ids(donor)
        for name in COMPARED:
            if baselines == 0 and name.startswith("relative"):
                continue
            np.testing.assert_array_equal(
                values(each, name), values(expected, name), err_msg=name
            )
    assert [pay(each).tolist() for each in chain(donor)] == before
    assert owners(donor) == {id(donor)}
    for each in old:
        assert household_ids(each) == [11 + number for number in range(len(replaced))]
