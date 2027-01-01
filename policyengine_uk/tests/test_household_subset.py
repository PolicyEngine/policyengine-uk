"""A branch holding some households gives them the whole simulation's values.

The property allowance election (uses_property_allowance) compares routes in
a branch holding only the households with someone choosing
(utils.household_subset), so that the comparisons cost in proportion to those
households. Households do not move each other's tax or benefits, except
through the formulas that read beyond their own households
(WHOLE_POPULATION_VARIABLES). So:

1. Each person's election and income tax are the same whether their household
   is simulated among others, some with no choice to make, or alone. The
   households are pensioners and landlords either side of the winter fuel
   payment charge's threshold, with finance costs near the property
   allowance, claiming Pension Credit and Universal Credit or not, so that
   some elections turn on the charge and so on benefits. The same holds with
   labour supply responses.
2. In a subset, each person has the value the whole simulation gives them,
   in its baseline too, and a data-built population's birthdays keep their
   places in the whole population's spread.
3. Each route the election compares is set on a branch holding only the
   households with a choice (PolicyEngine/policyengine-uk#2707).
4. WHOLE_POPULATION_VARIABLES lists exactly the formulas that read beyond
   their own households directly, every walk up to an ancestor simulation
   has been reviewed, and a subset works out none of the listed formulas but
   those it takes from the whole population, under current law or with
   labour supply responses.
5. A subset can hold its households several times over (``copies``). Each
   copy gives the values its own inputs give a whole simulation, whatever the
   other copies hold.
6. A subset takes its households' share of a value when the value is first
   read. Until then it holds the whole simulation's array and no copy of it.

test_household_subset_current_law.py tests how a subset reads current law.
"""

import ast
import inspect
import re
import weakref
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from policyengine_core.periods import period as as_period

import policyengine_uk
from policyengine_uk import CountryTaxBenefitSystem, Microsimulation, Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.utils.entered_fractions import entered_in_fractions
from policyengine_uk.utils.household_subset import (
    SHARED_CALCULATIONS,
    TAKEN_FROM_WHOLE_POPULATION,
    WHOLE_POPULATION,
    WHOLE_POPULATION_VARIABLES,
    _has_record,
    _TakenWhenRead,
    household_subset,
)
from policyengine_uk.variables.gov.hmrc.income_tax.allowances.makes_marriage_allowance_election import (
    same_bits,
)

COUNTRIES = ["ENGLAND", "SCOTLAND"]
AGES = [50, 66, 70, 80]
PENSIONS = [0, 11_500, 34_000, 35_000, 36_000, 60_000]
PROPERTY_RECEIPTS = [900, 2_000, 3_300, 12_000]
FINANCE_COSTS = [0, 675, 950, 1_200, 6_000]
SETTINGS = settings(
    max_examples=6,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
TAX = ["uses_property_allowance", "income_tax", "winter_fuel_payment_charge"]


@st.composite
def adult(draw):
    receipts = draw(st.sampled_from([0] + PROPERTY_RECEIPTS))
    return dict(
        age=draw(st.sampled_from(AGES)),
        private_pension_income=draw(st.sampled_from(PENSIONS)),
        employment_income=draw(st.sampled_from([0, 0, 20_000])),
        property_rental_income=receipts,
        property_income=receipts * draw(st.sampled_from([0.8, 0.95])),
        property_finance_costs=draw(st.sampled_from(FINANCE_COSTS)) if receipts else 0,
    )


@st.composite
def household(draw):
    families = [
        dict(
            adults=[draw(adult()) for _ in range(draw(st.integers(1, 2)))],
            claims_pc=draw(st.booleans()),
            claims_uc=draw(st.booleans()),
        )
        for _ in range(draw(st.integers(1, 2)))
    ]
    return dict(families=families, country=draw(st.sampled_from(COUNTRIES)))


# A pensioner household with no property, so no one in it chooses a route
# and the comparisons leave it out.
NO_CHOICE = dict(
    families=[
        dict(
            adults=[dict(age=70, private_pension_income=36_000)],
            claims_pc=True,
            claims_uc=False,
        )
    ],
    country="ENGLAND",
)


def landlord(costs, **income):
    """A landlord with receipts of £2,000, no expenses and the given finance
    costs, alone in an English household that would claim Pension Credit."""
    adult = dict(
        property_rental_income=2_000,
        property_income=2_000,
        property_finance_costs=costs,
        **income,
    )
    return dict(
        families=[dict(adults=[adult], claims_pc=True, claims_uc=False)],
        country="ENGLAND",
    )


# Two landlords who elect for partial relief, away from the default for
# receipts above the allowance. The first does so on tax before the winter
# fuel payment charge: the allowance saves £200 against £20 of finance-cost
# reduction. The second gives up £100 more tax before the charge, but
# expenses take their total income over £35,000 and so bring a £200 charge.
ELECTING = [
    landlord(100, age=40, employment_income=30_000),
    landlord(1_500, age=70, private_pension_income=33_500),
]


def situation(households, year):
    people, benunits, homes = {}, {}, {}
    for h, home in enumerate(households):
        members = []
        for f, family in enumerate(home["families"]):
            names = []
            for a, values in enumerate(family["adults"]):
                name = f"p{h}_{f}_{a}"
                people[name] = {
                    variable: {year: value} for variable, value in values.items()
                }
                names.append(name)
            benunits[f"b{h}_{f}"] = {
                "members": names,
                "would_claim_pc": {year: family["claims_pc"]},
                "would_claim_uc": {year: family["claims_uc"]},
            }
            members += names
        homes[f"h{h}"] = {"members": members, "country": {year: home["country"]}}
    return {"people": people, "benunits": benunits, "households": homes}


def results(simulation, year):
    return [np.asarray(simulation.calculate(name, year)) for name in TAX]


@SETTINGS
@given(st.lists(household(), min_size=2, max_size=3), st.sampled_from([2025, 2026]))
def test_the_election_does_not_depend_on_other_households(households, year):
    households = [NO_CHOICE] + ELECTING + households
    together = results(Simulation(situation=situation(households, year)), year)
    assert together[0][1:3].all()
    alone = [
        results(Simulation(situation=situation([home], year)), year)
        for home in households
    ]
    for k, name in enumerate(TAX):
        expected = np.concatenate([values[k] for values in alone])
        assert np.allclose(together[k], expected, atol=0.01), (name, households)


def test_routes_are_compared_on_only_the_households_with_a_choice(monkeypatch):
    # The pensioner landlord's choice turns on the winter fuel payment charge,
    # so comparing it works out the benefits the charge reads. Each route is
    # set on a branch of the one household with a choice, not of all three.
    routes_set = []
    set_input = Simulation.set_input

    def recording(simulation, variable_name, period, value):
        if variable_name == "uses_property_allowance":
            routes_set.append(len(value))
        return set_input(simulation, variable_name, period, value)

    monkeypatch.setattr(Simulation, "set_input", recording)
    households = [NO_CHOICE, NO_CHOICE, ELECTING[1]]
    simulation = Simulation(situation=situation(households, 2026))
    assert simulation.calculate("uses_property_allowance", 2026)[-1]
    assert routes_set and set(routes_set) == {1}, routes_set


def test_a_subset_gives_its_people_the_whole_simulations_values():
    households = [NO_CHOICE] + [
        dict(
            families=[
                dict(
                    adults=[
                        dict(
                            age=70,
                            private_pension_income=pension,
                            property_rental_income=2_000,
                            property_income=1_900,
                            property_finance_costs=950,
                        )
                    ],
                    claims_pc=True,
                    claims_uc=False,
                )
            ],
            country=country,
        )
        for pension, country in [(34_000, "ENGLAND"), (36_000, "SCOTLAND")]
    ]
    simulation = Simulation(
        situation=situation(households, 2026),
        reform={
            "gov.hmrc.income_tax.rates.uk[0].rate": {"2026-01-01.2100-12-31": 0.21}
        },
    )
    names = ["income_tax", "pension_credit", "winter_fuel_payment_charge"]
    whole = {name: np.asarray(simulation.calculate(name, 2026)) for name in names}
    baseline = np.asarray(simulation.baseline.calculate("income_tax", 2026))
    people = np.array([False, True, False])
    with household_subset(simulation, "test", people) as subset:
        assert subset.person.tolist() == [1]
        branch = subset.simulation
        assert branch.populations["household"].count == 1
        assert branch.baseline.populations["person"].count == 1
        for name in names:
            assert np.allclose(
                np.asarray(branch.calculate(name, 2026)), whole[name][[1]]
            ), name
        assert np.allclose(
            np.asarray(branch.baseline.calculate("income_tax", 2026)), baseline[[1]]
        )
    assert "test" not in simulation.branches
    assert "test" not in simulation.baseline.branches


@pytest.mark.parametrize("copies", [1, 3])
def test_a_subset_keeps_birthdays_placed_in_the_whole_population(copies):
    n = 60
    ids = np.arange(n)
    rng = np.random.default_rng(0)
    year = UKSingleYearDataset(
        person=pd.DataFrame(
            dict(
                person_id=ids,
                person_benunit_id=ids,
                person_household_id=ids,
                age=np.full(n, 66),
            )
        ),
        benunit=pd.DataFrame(dict(benunit_id=ids)),
        household=pd.DataFrame(
            dict(household_id=ids, household_weight=rng.lognormal(0, 1, n))
        ),
        fiscal_year=2025,
    )
    simulation = Microsimulation(dataset=UKMultiYearDataset(datasets=[year]))
    people = ids % 3 == 0
    with household_subset(simulation, "test", people, copies=copies) as subset:
        in_subset = np.asarray(
            subset.simulation.calculate("months_since_last_birthday", 2026)
        )
    whole = np.asarray(simulation.calculate("months_since_last_birthday", 2026))
    assert np.array_equal(in_subset, np.tile(whole[people], copies))


@pytest.mark.parametrize("copies", [1, 3])
@pytest.mark.parametrize(
    "variable",
    ["household_wealth_decile", "shareholding", "consumption_shareholding"],
)
def test_a_subset_keeps_households_places_in_the_whole_population(variable, copies):
    # Ranked or shared out among the subset's households, or their copies,
    # these would differ from the whole population's, and between copies.
    count = 60
    ids = np.arange(count)
    amounts = np.random.default_rng(0).lognormal(10, 1, count)
    year = UKSingleYearDataset(
        person=pd.DataFrame(
            dict(
                person_id=ids,
                person_benunit_id=ids,
                person_household_id=ids,
                age=np.full(count, 40),
            )
        ),
        benunit=pd.DataFrame(dict(benunit_id=ids)),
        household=pd.DataFrame(
            dict(
                household_id=ids,
                household_weight=np.ones(count),
                corporate_wealth=amounts,
                food_and_non_alcoholic_beverages_consumption=amounts,
            )
        ),
        fiscal_year=2026,
    )
    simulation = Microsimulation(dataset=UKMultiYearDataset(datasets=[year]))
    people = ids % 3 == 0
    with household_subset(simulation, "test", people, copies=copies) as subset:
        in_subset = np.asarray(subset.simulation.calculate(variable, 2026))
    whole = np.asarray(simulation.calculate(variable, 2026))
    assert len(np.unique(whole[people])) > 1
    assert np.array_equal(in_subset, np.tile(whole[people], copies))


def test_the_copies_keep_which_entries_lost_a_fraction_of_a_penny():
    # float32 holds £20,000.001 as £20,000, and the simulation marks the entry
    # (utils.entered_fractions).
    simulation = Simulation(situation=situation([COUPLE, EMPLOYED], 2026))
    name, year = "employment_income_before_lsr", as_period(2026)
    simulation.set_input(name, 2026, np.array([20_000.001, 6_000.0, 30_000.0]))
    in_the_couple = np.array([True, True, False])
    with household_subset(simulation, "test", in_the_couple, copies=2) as subset:
        person = subset.simulation.populations["person"]
        lost = entered_in_fractions(person, name, year)
    assert lost.tolist() == [True, False, True, False]


def test_the_copies_values_keep_their_masks():
    simulation = Simulation(situation=situation([COUPLE, EMPLOYED], 2026))
    plain = np.array([1.0, 2.0, 3.0])
    masked = np.ma.array([4.0, 5.0, 6.0], mask=[True, False, False])
    in_the_couple = np.array([True, True, False])
    with household_subset(simulation, "test", in_the_couple, copies=2) as subset:
        values = subset.take_each([plain, masked])
        assert type(subset.take_each([plain, plain])) is np.ndarray
    assert np.ma.getmaskarray(values).tolist() == [False, False, True, False]
    assert np.ma.getdata(values).tolist() == [1, 2, 4, 5]
    second_copy = subset.one_copy(values, 1)
    assert np.ma.getmaskarray(second_copy).tolist() == [True, False]
    assert np.ma.getdata(second_copy).tolist() == [4, 5]


# Two people at work: a Scottish couple, one past State Pension age, who
# claim Pension Credit and Universal Credit, and someone on £30,000 alone.
COUPLE = dict(
    families=[
        dict(
            adults=[
                dict(age=40, employment_income=20_000),
                dict(age=67, private_pension_income=9_000, employment_income=6_000),
            ],
            claims_pc=True,
            claims_uc=True,
        )
    ],
    country="SCOTLAND",
)
EMPLOYED = dict(
    families=[
        dict(
            adults=[dict(age=40, employment_income=30_000)],
            claims_pc=False,
            claims_uc=False,
        )
    ],
    country="ENGLAND",
)
# Pay into a net pay scheme and a personal pension relieved at source, which
# raises the rate limits: the low earner's pension payment weighs its cases on
# copies of the household.
CONTRIBUTOR = dict(
    families=[
        dict(
            adults=[
                dict(
                    age=40,
                    employment_income=56_000,
                    employee_pension_contributions=2_000,
                    personal_pension_contributions=8_000,
                )
            ],
            claims_pc=False,
            claims_uc=False,
        )
    ],
    country="ENGLAND",
)
LABOUR_SUPPLY_RESPONSES = {
    "gov.simulation.labour_supply_responses.income_elasticity": {
        "2026-01-01.2100-12-31": -0.05
    },
    "gov.simulation.labour_supply_responses.substitution_elasticity": {
        "2026-01-01.2100-12-31": 0.25
    },
    "gov.hmrc.income_tax.rates.uk[0].rate": {"2026-01-01.2100-12-31": 0.21},
}


# Amounts worked out from a person, their benefit unit and their household.
COPIED = [
    "income_tax",
    "national_insurance",
    "universal_credit",
    "pension_credit",
    "winter_fuel_payment",
    "council_tax_benefit",
    "household_net_income",
]
BASIC_RATE_OF_21_PERCENT = {
    "gov.hmrc.income_tax.rates.uk[0].rate": {"2026-01-01.2100-12-31": 0.21}
}


def for_each_person(simulation, name):
    return np.asarray(simulation.calculate(name, 2026, map_to="person"))


def test_households_held_three_times_give_each_copy_its_own_values():
    households = [NO_CHOICE, COUPLE, EMPLOYED]
    kept = np.array([False, True, True, True])
    pay = np.array([0, 20_000, 6_000, 30_000], dtype=np.float32)
    pay_in_each_copy = [pay, pay * 0, pay * 3]
    simulation = Simulation(situation=situation(households, 2026))
    # Worked out before the copies are made, so each copy starts from it.
    simulation.calculate("household_net_income", 2026)
    with household_subset(simulation, "test", kept, copies=3) as subset:
        branch = subset.simulation
        assert subset.copies == 3
        assert subset.person.tolist() == [1, 2, 3] * 3
        assert branch.populations["household"].count == 6
        assert branch.populations["household"].members_entity_id.tolist() == [
            *[0, 0, 1],
            *[2, 2, 3],
            *[4, 4, 5],
        ]
        assert subset.take(pay).tolist() == [20_000, 6_000, 30_000] * 3
        branch.set_input("employment_income", 2026, subset.take_each(pay_in_each_copy))
        held = {name: for_each_person(branch, name) for name in COPIED}
        by_copy = [
            {
                name: subset.expand(subset.one_copy(values, copy))
                for name, values in held.items()
            }
            for copy in range(3)
        ]
    for values, own_pay in zip(by_copy, pay_in_each_copy):
        alone = Simulation(situation=situation(households, 2026))
        alone.set_input("employment_income", 2026, own_pay)
        for name in COPIED:
            expected = np.where(kept, for_each_person(alone, name), 0)
            assert np.array_equal(values[name], expected), (name, own_pay)
    taxes = [values["income_tax"][3] for values in by_copy]
    assert len(set(taxes)) == 3, taxes


@pytest.mark.parametrize("copies", [1, 3])
def test_a_subset_holds_every_value_its_people_have(copies):
    # Three copies of 360 people are enough for the values of one copy to be
    # repeated, and three of their 240 households are not.
    households = [NO_CHOICE] + [COUPLE, EMPLOYED] * 120
    simulation = Simulation(situation=situation(households, 2026))
    simulation.calculate("household_net_income", 2026)
    # An array can mask entries, as a reform's formula may return.
    people = simulation.populations["person"].count
    masked = np.ma.array(np.arange(people), mask=np.arange(people) % 5 == 0)
    simulation.set_input("gift_aid", 2026, masked)
    held = [
        (name, period, simulation.get_array(name, period))
        for name in simulation.tax_benefit_system.variables
        for period in simulation.get_known_periods(name)
    ]
    kinds = {type(values).__name__ for _, _, values in held}
    assert {"ndarray", "EnumArray", "MaskedArray"} <= kinds, kinds
    kept = np.arange(people) > 0
    with household_subset(simulation, "test", kept, copies=copies) as subset:
        branch = subset.simulation
        for name, period, values in held:
            # The first of each entity is the one left out.
            expected = values[np.tile(np.arange(1, len(values)), copies)]
            actual = branch.get_array(name, period)
            assert type(actual) is type(expected), name
            assert same_bits(actual, expected), name
            assert getattr(actual, "possible_values", None) is getattr(
                values, "possible_values", None
            ), name


def stored_array(simulation, name):
    """The array ``simulation`` stores for a variable in 2026, as it stands."""
    storage = simulation.get_holder(name)._memory_storage
    (values,) = [
        array for key, array in storage._arrays.items() if key.endswith(":2026")
    ]
    return values


@pytest.mark.parametrize("copies", [1, 3])
def test_a_subset_copies_a_value_only_when_it_is_read(copies):
    reform = {"gov.hmrc.income_tax.rates.uk[0].rate": {"2026": 0.21}}
    simulation = Simulation(
        situation=situation([NO_CHOICE, COUPLE, EMPLOYED], 2026), reform=reform
    )
    for whole in (simulation, simulation.baseline):
        whole.calculate("income_tax", 2026)
    kept = np.array([False, True, True, False])
    with household_subset(simulation, "test", kept, copies=copies) as subset:
        for whole, branch in (
            (simulation, subset.simulation),
            (simulation.baseline, subset.simulation.baseline),
        ):
            held = stored_array(whole, "income_tax")
            assert np.shares_memory(stored_array(branch, "income_tax"), held)
            read = branch.get_array("income_tax", 2026)
            assert same_bits(read, held[[1, 2] * copies])
            assert stored_array(branch, "income_tax") is read
            # What the branch reads is its own, so nothing written into it can
            # reach the whole simulation's values.
            assert read.flags.writeable
            assert not np.shares_memory(read, held)


@pytest.mark.parametrize("read_first", [False, True], ids=["unread", "read"])
def test_a_branch_or_subset_of_a_subset_holds_its_peoples_values(read_first):
    simulation = Simulation(
        situation=situation([NO_CHOICE, COUPLE, EMPLOYED, COUPLE], 2026)
    )
    tax = simulation.calculate("income_tax", 2026)
    assert len(set(tax.tolist())) > 2
    kept = np.array([False, True, True, True, False, False])
    with household_subset(simulation, "outer", kept, copies=3) as outer:
        if read_first:
            outer.simulation.get_array("income_tax", 2026)
        branch = outer.simulation.get_branch("branch")
        assert same_bits(branch.get_array("income_tax", 2026), tax[[1, 2, 3] * 3])
        # The couple of the second copy.
        couple = np.isin(np.arange(9), [3, 4])
        with household_subset(outer.simulation, "inner", couple, copies=2) as inner:
            assert inner.person.tolist() == [3, 4, 3, 4]
            values = inner.simulation.get_array("income_tax", 2026)
            assert same_bits(values, tax[[1, 2, 1, 2]])


@pytest.mark.parametrize("copies", [1, 3])
def test_a_subset_of_a_subset_holds_positions_once_for_each_entity(copies):
    # Positions take up more than most values do, so holding them again for each
    # value would need more memory than copying the values.
    simulation = Simulation(
        situation=situation([NO_CHOICE, COUPLE, EMPLOYED, COUPLE], 2026)
    )
    simulation.calculate("household_net_income", 2026)
    outer_people = np.array([False, True, True, True, False, False])
    couple = np.array([True, True, False])
    with household_subset(simulation, "outer", outer_people) as outer:
        with household_subset(outer.simulation, "inner", couple, copies) as inner:
            for branch, enough in (
                (inner.simulation, 100),
                (inner.simulation.baseline, 0),
            ):
                for population in branch.populations.values():
                    unread = [
                        values
                        for holder in population._holders.values()
                        for values in holder._memory_storage._arrays.values()
                        if isinstance(values, _TakenWhenRead)
                    ]
                    assert len(unread) > enough
                    assert len({id(values.taking.kept) for values in unread}) == 1


def test_core_copies_a_value_shared_with_a_branch_by_its_copy_method():
    # A subset relies on it (household_subset._TakenWhenRead): what core stores
    # for a branch at the first read is what the shared array's copy() returns.
    class Recorded(np.ndarray):
        def copy(self, order="C"):
            return np.array([7.0, 8.0])

    simulation = Simulation(situation=situation([COUPLE], 2026))
    shared = np.array([1.0, 2.0]).view(Recorded)
    simulation.set_input("gift_aid", 2026, np.array([1.0, 2.0]))
    storage = simulation.get_holder("gift_aid")._memory_storage
    (key,) = [key for key in storage._arrays if key.endswith(":2026")]
    storage._arrays[key] = shared
    branch = simulation.get_branch("branch")
    # And of a branch's branch, which gets a view of the view.
    for reader in (branch.get_branch("another"), branch):
        assert reader.get_array("gift_aid", 2026).tolist() == [7.0, 8.0]
    assert storage._arrays[key] is shared


@pytest.mark.parametrize("left_out", [[NO_CHOICE], []], ids=["some", "every"])
def test_copies_of_a_household_do_not_affect_each_other(left_out):
    # Copies are made where every household is kept too, and in the baseline.
    simulation = Simulation(
        situation=situation([COUPLE, EMPLOYED] + left_out, 2026),
        reform=BASIC_RATE_OF_21_PERCENT,
    )
    kept = np.array([True, True, True] + [False] * len(left_out))
    whole = {name: for_each_person(simulation, name)[kept] for name in COPIED}
    baseline_tax = np.asarray(simulation.baseline.calculate("income_tax", 2026))[kept]
    pay = np.asarray(simulation.calculate("employment_income", 2026))
    with household_subset(simulation, "test", kept, copies=3) as subset:
        branch = subset.simulation
        assert branch is not simulation
        # Everyone in the second copy earns £200,000 more.
        branch.set_input(
            "employment_income", 2026, subset.take_each([pay, pay + 200_000, pay])
        )
        for name, expected in whole.items():
            first, second, third = for_each_person(branch, name).reshape(3, -1)
            assert np.array_equal(first, expected), name
            assert np.array_equal(third, expected), name
            if name in ("income_tax", "household_net_income"):
                assert (second > expected).all(), name
        assert np.array_equal(
            np.asarray(branch.baseline.calculate("income_tax", 2026)),
            np.tile(baseline_tax, 3),
        )
    assert "test" not in simulation.branches
    assert "test" not in simulation.baseline.branches


def test_labour_supply_responses_give_each_household_its_tax_alone():
    # The working landlord's earnings respond to the reform, and a subset
    # takes that response from the whole population.
    households = [EMPLOYED] + ELECTING
    year = 2026
    together = results(
        Simulation(
            situation=situation(households, year), reform=LABOUR_SUPPLY_RESPONSES
        ),
        year,
    )
    alone = [
        results(
            Simulation(
                situation=situation([home], year), reform=LABOUR_SUPPLY_RESPONSES
            ),
            year,
        )
        for home in households
    ]
    for k, name in enumerate(TAX):
        expected = np.concatenate([values[k] for values in alone])
        assert np.allclose(together[k], expected, atol=0.01), name


# Reading a population weight, ranking, taking a median or spreading records
# by weight reads the whole population, and response_source reads an ancestor
# simulation. A person's or benefit unit's weight is their household's, so
# the weights themselves read only it.
READS_BEYOND_HOUSEHOLDS = re.compile(
    r"""["'](household_weight|person_weight|benunit_weight)["']"""
    r"|stratified_uniform\(|decile_rank\(|\.median\(|percentile\(|response_source\("
)
WEIGHTS = {"household_weight", "person_weight", "benunit_weight"}


def test_every_formula_that_reads_beyond_its_households_is_listed():
    reading = set()
    for name, variable in CountryTaxBenefitSystem().variables.items():
        for formula in variable.formulas.values():
            if READS_BEYOND_HOUSEHOLDS.search(inspect.getsource(formula)):
                reading.add(name)
    assert reading - WEIGHTS == WHOLE_POPULATION_VARIABLES, (
        "Add a formula that reads beyond its own households to "
        "utils.household_subset.WHOLE_POPULATION_VARIABLES, or drop one that "
        "no longer does: missing "
        f"{sorted(reading - WEIGHTS - WHOLE_POPULATION_VARIABLES)}, stale "
        f"{sorted(WHOLE_POPULATION_VARIABLES - reading)}"
    )


# Each function that walks up the parent_branch chain, by file, and what it
# reads there: a calculation depth (Simulation.set_input), branch names or
# whether the parent may differ from current law (its changed_from_baseline,
# read by Simulation.drop_computed_arrays), which are the same in a household
# subset, which reforms are installed on the system that a branch shares with its
# parent (Simulation._install_switched_on_reforms and _track_reform_switches),
# whether there is a parent at all (Simulation._record_input), or an ancestor's
# labour supply response (response_source), which a subset takes from the whole
# population instead.
REVIEWED_ANCESTOR_WALKS = {
    "simulation.py": {
        "_install_switched_on_reforms",
        "_record_input",
        "_track_reform_switches",
        "drop_computed_arrays",
        "set_input",
    },
    "utils/aggregate_impact/guard.py": {"_visible_branches"},
    "utils/labour_supply_responses.py": {"response_source"},
    "utils/supplied_inputs.py": {"_visible_branch_names"},
}


def test_every_walk_up_to_an_ancestor_simulation_is_reviewed():
    package = Path(policyengine_uk.__file__).parent
    walks = {}
    for path in sorted(package.rglob("*.py")):
        relative = path.relative_to(package).as_posix()
        if relative.startswith("tests/"):
            continue
        for function in ast.walk(ast.parse(path.read_text())):
            if isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef)) and any(
                getattr(node, "attr", None) == "parent_branch"
                or (isinstance(node, ast.Constant) and node.value == "parent_branch")
                for node in ast.walk(function)
            ):
                walks.setdefault(relative, set()).add(function.name)
    assert walks == REVIEWED_ANCESTOR_WALKS, (
        "A function walks up to an ancestor simulation. If it reads the "
        "ancestor's values, a household subset (utils.household_subset) "
        "gets the whole population's: list the formulas that use it in "
        "WHOLE_POPULATION_VARIABLES, then add it here. Found "
        f"{walks}"
    )


@pytest.mark.parametrize(
    "reform",
    [None, LABOUR_SUPPLY_RESPONSES],
    ids=["current law", "labour supply responses"],
)
def test_a_subset_works_out_no_formula_that_reads_beyond_its_households(
    monkeypatch, reform
):
    # The pensioner landlord's choice turns on the winter fuel payment charge,
    # so the subset works out the charge and the relevant benefits it reads;
    # the couple claim them, and with labour supply responses earnings
    # respond to the reform. The couple are married, so their Marriage
    # Allowance election is weighed on copies of their household, and so are
    # the contributor's cases for the low earner's pension payment.
    worked_out, worked_out_on_copies = set(), set()
    run_formula = Simulation._run_formula

    def recording(simulation, variable, population, period):
        whole = getattr(simulation, WHOLE_POPULATION, None)
        if whole is not None:
            worked_out.add(variable.name)
            _, positions = whole
            if len(np.unique(positions["person"])) < len(positions["person"]):
                worked_out_on_copies.add(variable.name)
        return run_formula(simulation, variable, population, period)

    monkeypatch.setattr(Simulation, "_run_formula", recording)
    households = [NO_CHOICE, COUPLE, EMPLOYED] + ELECTING + [CONTRIBUTOR]
    inputs = situation(households, 2026)
    inputs["benunits"]["b1_0"]["is_married"] = {2026: True}
    for name in inputs["benunits"]["b1_0"]["members"]:
        inputs["people"][name]["is_claimant_or_partner"] = {2026: True}
    simulation = Simulation(situation=inputs, reform=reform)
    simulation.calculate("income_tax", 2026)
    assert "income_tax_before_winter_fuel_payment_charge" in worked_out_on_copies
    worked_out_on_copies.clear()
    simulation.calculate("low_earners_pension_payment", 2026)
    assert "income_tax_pre_charges" in worked_out_on_copies
    charge = {
        "winter_fuel_payment_charge",
        "is_on_pension_credit",
        "is_on_universal_credit",
    }
    assert charge <= worked_out
    read = worked_out & (WHOLE_POPULATION_VARIABLES - TAKEN_FROM_WHOLE_POPULATION)
    assert not read, (
        f"A household subset now works out {sorted(read)}, which read beyond "
        "their own households, so it would give them other values. Take "
        "their whole-population value in a subset, as "
        "months_since_last_birthday does, and list them in "
        "TAKEN_FROM_WHOLE_POPULATION."
    )


def test_dropped_subset_releases_branch_arrays():
    simulation = Simulation(
        situation=situation([NO_CHOICE, COUPLE, EMPLOYED], 2026),
        reform={
            "gov.hmrc.income_tax.rates.uk[0].rate": {"2026-01-01.2100-12-31": 0.21}
        },
    )
    expected = np.asarray(simulation.calculate("income_tax", 2026)).copy()
    expected_base = np.asarray(simulation.baseline.calculate("income_tax", 2026)).copy()
    people = np.array([False, True, True, False])
    with household_subset(simulation, "release_check", people) as subset:
        branch = subset.simulation
        baseline_branch = branch.baseline
        assert branch is not simulation
        assert baseline_branch is not simulation.baseline
        branch.calculate("income_tax", 2026)
        child = branch.get_branch("leftover_child")
        child.calculate("income_tax", 2026)
        assert any(p._holders for p in branch.populations.values())
        assert any(p._holders for p in baseline_branch.populations.values())
        assert any(p._holders for p in child.populations.values())
    assert "release_check" not in simulation.branches
    assert "release_check" not in simulation.baseline.branches
    for dropped in (branch, baseline_branch, child):
        assert not dropped.branches
        assert not any(p._holders for p in dropped.populations.values())
        assert not dropped._fast_cache
        assert not getattr(dropped, "_model_values", {})
        assert getattr(dropped, WHOLE_POPULATION, None) is None
    assert np.array_equal(simulation.calculate("income_tax", 2026), expected)
    assert np.array_equal(
        simulation.baseline.calculate("income_tax", 2026), expected_base
    )


def arrays_of(simulation):
    """Every array with an entry for each entity that ``simulation`` holds."""
    held = [
        *simulation.__dict__.get("_entered_fractions", {}).values(),
        *simulation.__dict__.get("_model_values", {}).values(),
    ]
    for key, population in simulation.populations.items():
        held.append(population.ids)
        for holder in population._holders.values():
            held += holder._memory_storage._arrays.values()
        if key != "person":
            held += [
                population._members_entity_id,
                population._members_role,
                population._members_position,
                population._ordered_members_map,
            ]
    return [array for array in held if isinstance(array, np.ndarray)]


@pytest.mark.parametrize("copies", [1, 3])
def test_a_dropped_subset_keeps_no_array(copies):
    # policyengine-core keeps the branches a calculation makes until that
    # calculation ends, so what a dropped one still holds adds up.
    simulation = Simulation(situation=situation([COUPLE, EMPLOYED], 2026))
    simulation.set_input(
        "employment_income_before_lsr", 2026, np.array([20_000.001, 6_000.0, 30_000.0])
    )
    simulation.calculate("income_tax", 2026)
    in_the_couple = np.array([True, True, False])
    with household_subset(simulation, "test", in_the_couple, copies) as subset:
        branch = subset.simulation
        branch.calculate("income_tax", 2026)
        # Council Tax Reduction asks what the tax would be without some income.
        # The branch keeps that calculation for other formulas to share.
        branch.calculate("council_tax_benefit", 2026)
        shared = list(getattr(branch, SHARED_CALCULATIONS).values())
        assert shared
        # Read these, so that the branch holds them.
        benunit = branch.populations["benunit"]
        assert len(benunit.members_position) == len(benunit.ordered_members_map)
        kept = [
            weakref.ref(array)
            for simulation_dropped in (branch, *shared)
            for array in arrays_of(simulation_dropped)
        ]
        assert branch._entered_fractions
        assert len(kept) > 100
        del subset, benunit
    assert branch.branch_name == "test"
    for simulation_dropped in (branch, *shared):
        assert arrays_of(simulation_dropped) == []
    assert SHARED_CALCULATIONS not in branch.__dict__
    assert [array().shape for array in kept if array() is not None] == []


def test_a_dropped_subset_frees_its_recorded_pennies():
    simulation = Simulation(situation=situation([COUPLE, EMPLOYED], 2026))
    pay = np.array([140_000.011, 6_000.0, 30_000.0])
    simulation.set_input("employment_income_before_lsr", 2026, pay)
    in_the_couple = np.array([True, True, False])
    with household_subset(simulation, "test", in_the_couple) as subset:
        branch = subset.simulation
        assert list(branch._childcare_pennies.values()) == [{0: 140_000.011}]
        del subset
    assert "_childcare_pennies" not in branch.__dict__
    assert simulation._childcare_pennies


def test_empty_holders_are_created_only_when_the_subset_needs_them():
    simulation = Simulation(situation=situation([NO_CHOICE, COUPLE], 2026))
    name = "gift_aid_charge"
    original = simulation.get_holder(name)
    people = np.array([False, True, True])
    with household_subset(simulation, "couple", people) as homes:
        assert name not in homes.simulation.populations["person"]._holders
        assert np.array_equal(homes.simulation.calculate(name, 2026), [0, 0])
    assert simulation.get_holder(name) is original


@pytest.mark.parametrize(
    "record,kept_rows",
    [
        ("_split_omissions", True),
        ("_unrelated_omissions", True),
        ("_a_record_added_later", False),
    ],
)
def test_a_holder_with_a_record_but_no_value_stays_in_the_subset(record, kept_rows):
    simulation = Simulation(situation=situation([NO_CHOICE, COUPLE], 2026))
    holder = simulation.get_holder("gift_aid_charge")
    assert not holder._memory_storage._arrays
    slot = "default", as_period(2026)
    setattr(holder, record, {slot: np.array([True, False, True])})
    people = np.array([False, True, True])
    with household_subset(simulation, "couple", people) as homes:
        holders = homes.simulation.populations["person"]._holders
        rows = getattr(holders["gift_aid_charge"], record)[slot]
        assert rows.tolist() == ([False, True] if kept_rows else [True, False, True])


def test_a_holder_with_only_a_calculated_value_stays_in_the_subset():
    simulation = Simulation(situation=situation([NO_CHOICE, COUPLE], 2026))
    name = "gift_aid_charge"
    holder = simulation.get_holder(name)
    values = np.array([10, 20, 30], dtype=np.float32)
    holder.put_in_cache(values, as_period(2026), derived=True)
    assert not _has_record(holder)
    people = np.array([False, True, True])
    with household_subset(simulation, "couple", people) as homes:
        assert homes.simulation.calculate(name, 2026).tolist() == [20, 30]
    assert holder.get_array(as_period(2026)).tolist() == [10, 20, 30]
