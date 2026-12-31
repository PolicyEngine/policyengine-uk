"""``Microsimulation`` weights each result by the household it belongs to.

A survey household's weight is the number of real households it stands for.
``Microsimulation`` builds on policyengine-core's class of the same name, which
gives a person, a family and a household the weight of the household, for the
whole year, whichever period the caller asks for.

All data here are made up: five people in four families and three households.
"""

import warnings

import numpy as np
import pandas as pd
import pytest
from microdf import MicroDataFrame, MicroSeries
from policyengine_core.simulations import Microsimulation as CoreMicrosimulation

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.model_api import ADD, DIVIDE, Person, Reform, Variable
from policyengine_uk.model_api import YEAR as YEARLY

pytestmark = [
    pytest.mark.usefixtures("cloned_uk_tax_benefit_system"),
    pytest.mark.filterwarnings("ignore:Dataset-built Microsimulation"),
]

YEAR = 2025
LATER_YEAR = 2027
JUNE = f"{YEAR}-06"
MONTHS = [f"{YEAR}-{month:02}" for month in range(1, 13)]

HOUSEHOLD_WEIGHTS = [1_200, 700.5, 333.25]
# The position of the household of each person, and of each family.
HOUSEHOLD_OF = {
    "person": [0, 0, 1, 1, 2],
    "benunit": [0, 1, 1, 2],
    "household": [0, 1, 2],
}


def weights_of(entity, household_weights=HOUSEHOLD_WEIGHTS) -> list:
    """The weight of the household of each of the entity's members."""
    return np.asarray(household_weights)[HOUSEHOLD_OF[entity]].tolist()


def situation(person_weights=None, benunit_weights=None) -> dict:
    """A couple, two people who share a home, and one who lives alone."""

    def household(members, weight, region, rent):
        return {
            "members": members,
            "household_weight": {YEAR: weight},
            "region": {YEAR: region},
            "rent": {YEAR: rent},
        }

    people = {
        "first_partner": {"age": 45, "employment_income": 60_000},
        "second_partner": {"age": 40, "employment_income": 18_000},
        "low_earner": {"age": 30, "employment_income": 6_000},
        "pensioner": {"age": 70, "employment_income": 0},
        "single_person": {"age": 28, "employment_income": 35_000},
    }
    if person_weights is not None:
        for person, weight in zip(people.values(), person_weights, strict=True):
            person["person_weight"] = weight
    benunits = {
        "couple": {"members": ["first_partner", "second_partner"]},
        "low_earner_family": {"members": ["low_earner"]},
        "pensioner_family": {"members": ["pensioner"]},
        "single_person_family": {"members": ["single_person"]},
    }
    if benunit_weights is not None:
        for benunit, weight in zip(benunits.values(), benunit_weights, strict=True):
            benunit["benunit_weight"] = {YEAR: weight}
    return {
        "people": {
            name: {variable: {YEAR: value} for variable, value in person.items()}
            for name, person in people.items()
        },
        "benunits": benunits,
        "households": {
            "couple_home": household(
                ["first_partner", "second_partner"], 1_200, "LONDON", 0
            ),
            "shared_home": household(
                ["low_earner", "pensioner"], 700.5, "WALES", 7_200
            ),
            "single_home": household(["single_person"], 333.25, "SCOTLAND", 0),
        },
    }


@pytest.fixture(scope="module")
def weighted(cloned_uk_tax_benefit_system) -> Microsimulation:
    return Microsimulation(situation=situation())


@pytest.fixture(scope="module")
def plain(cloned_uk_tax_benefit_system) -> Simulation:
    """The same people in a ``Simulation``, whose results have no weights."""
    return Simulation(situation=situation())


def weighted_total(values, entity) -> float:
    """A total of plain values, weighted without ``Microsimulation``."""
    return float(np.dot(np.asarray(values, dtype=float), weights_of(entity)))


def test_the_class_builds_on_cores():
    assert issubclass(Microsimulation, CoreMicrosimulation)
    assert issubclass(Microsimulation, Simulation)
    own_methods = {
        name for name, member in vars(Microsimulation).items() if callable(member)
    }
    assert own_methods == {"__init__", "calculate"}


@pytest.mark.parametrize(
    ("variable", "entity"),
    [
        ("income_tax", "person"),
        ("ni_class_1_employee", "person"),
        ("universal_credit", "benunit"),
        ("household_net_income", "household"),
    ],
)
def test_a_month_has_the_years_weights(weighted, plain, variable, entity):
    month = weighted.calculate(variable, JUNE)
    assert month.weights.tolist() == weights_of(entity)
    np.testing.assert_array_equal(month, plain.calculate(variable, JUNE))


def test_twelve_months_add_up_to_the_year(weighted, plain):
    # National Insurance is worked out for each month, and Income Tax for the
    # year, of which a month is a twelfth.
    for variable in ("ni_class_1_employee", "income_tax"):
        year_total = weighted_total(plain.calculate(variable, YEAR), "person")
        assert year_total > 1_000_000
        assert weighted.calculate(variable, YEAR).sum() == pytest.approx(year_total)
        by_hand = sum(weighted.calculate(variable, month).sum() for month in MONTHS)
        assert by_hand == pytest.approx(year_total)

        added = weighted.calculate_add(variable, YEAR)
        assert type(added) is MicroSeries
        assert added.weights.tolist() == weights_of("person")
        assert added.sum() == pytest.approx(year_total)


def test_a_supplied_person_weight_does_not_weight_results(plain):
    supplied = Microsimulation(situation=situation(person_weights=[1, 2, 3, 4, 5]))
    person_weight = np.asarray(supplied.calculate("person_weight", YEAR))
    assert person_weight.tolist() == [1, 2, 3, 4, 5]
    income_tax = supplied.calculate("income_tax", YEAR)
    assert income_tax.weights.tolist() == weights_of("person")
    assert income_tax.sum() == pytest.approx(
        weighted_total(plain.calculate("income_tax", YEAR), "person")
    )
    # A family's weight was the largest of its members' supplied weights.
    universal_credit = supplied.calculate("universal_credit", YEAR)
    assert universal_credit.weights.tolist() == weights_of("benunit")


def test_a_supplied_benunit_weight_does_not_weight_results():
    supplied = Microsimulation(situation=situation(benunit_weights=[1, 2, 3, 4]))
    benunit_weight = np.asarray(supplied.calculate("benunit_weight", YEAR))
    assert benunit_weight.tolist() == [1, 2, 3, 4]
    family_pay = supplied.calculate("employment_income", YEAR, map_to="benunit")
    assert family_pay.weights.tolist() == weights_of("benunit")


def test_weights_are_not_stored_as_computed_values():
    """An export with computed values doesn't gain a copy of the weights."""
    simulation = Microsimulation(situation=situation())
    simulation.calculate("employment_income", YEAR)
    simulation.calculate("employment_income", YEAR, map_to="benunit")
    exported = simulation.to_input_dataframe(include_computed_variables=True)
    names = {column.split("__")[0] for column in exported.columns}
    assert "household_weight" in names
    assert names.isdisjoint({"person_weight", "benunit_weight"})


@pytest.mark.parametrize("year", [YEAR, LATER_YEAR])
@pytest.mark.parametrize(
    ("variables", "map_to", "entity"),
    [
        pytest.param("income_tax", None, "person", id="person-amount"),
        pytest.param("universal_credit", None, "benunit", id="benunit-amount"),
        pytest.param("household_net_income", None, "household", id="household-amount"),
        pytest.param("household_net_income", "person", "person", id="to-person"),
        pytest.param("income_tax", "benunit", "benunit", id="to-benunit"),
        pytest.param("income_tax", "household", "household", id="to-household"),
        pytest.param("region", None, "household", id="text"),
        pytest.param("is_SP_age", None, "person", id="true-or-false"),
        pytest.param(
            ["employment_income", "income_tax"], None, "person", id="frame-one-entity"
        ),
        pytest.param(
            ["universal_credit", "income_tax", "household_net_income"],
            None,
            "benunit",
            id="frame-several-entities",
        ),
    ],
)
def test_yearly_results_keep_their_weights(
    weighted, plain, variables, map_to, entity, year
):
    household_weights = HOUSEHOLD_WEIGHTS
    if year != YEAR:
        # The weights grow with the population after the year they are given for.
        household_weights = plain.calculate("household_weight", year)
        assert (household_weights > HOUSEHOLD_WEIGHTS).all()

    if isinstance(variables, list):
        result = weighted.calculate_dataframe(variables, year, map_to)
        expected = plain.calculate_dataframe(variables, year, map_to)
        assert type(result) is MicroDataFrame
        pd.testing.assert_frame_equal(pd.DataFrame(result), expected)
    else:
        result = weighted.calculate(variables, year, map_to=map_to)
        expected = plain.calculate(variables, year, map_to=map_to)
        assert type(result) is MicroSeries
        assert result.to_list() == expected.tolist()
        assert result.dtype == pd.Series(expected).dtype
        assert len(set(expected.tolist())) > 1
    assert np.asarray(result.weights).tolist() == weights_of(entity, household_weights)


def dataset() -> UKSingleYearDataset:
    """The same households as survey records, with no ``person_weight``."""
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2, 3, 4, 5],
                "person_benunit_id": [1, 1, 2, 3, 4],
                "person_household_id": [1, 1, 2, 2, 3],
                "age": [45, 40, 30, 70, 28],
                "employment_income": [60_000.0, 18_000.0, 6_000.0, 0.0, 35_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2, 3, 4]}),
        household=pd.DataFrame(
            {
                "household_id": [1, 2, 3],
                "household_weight": HOUSEHOLD_WEIGHTS,
                "region": ["LONDON", "WALES", "SCOTLAND"],
                "tenure_type": ["OWNED_OUTRIGHT", "RENT_PRIVATELY", "OWNED_OUTRIGHT"],
                "rent": [0.0, 7_200.0, 0.0],
                "council_tax": [1_500.0, 1_200.0, 900.0],
            }
        ),
        fiscal_year=YEAR,
    )


def assert_weighted_by_household(simulation, year, household_weights):
    """Results of ``year`` have these weights, given in household order."""
    households = simulation.populations["household"]
    benunits = simulation.populations["benunit"]
    of_people = np.asarray(household_weights)[households.members_entity_id]
    first_members = np.unique(benunits.members_entity_id, return_index=True)[1]
    for variable, expected in (
        ("income_tax", of_people),
        ("universal_credit", of_people[first_members]),
        ("household_net_income", np.asarray(household_weights)),
    ):
        weights = np.asarray(simulation.calculate(variable, year).weights)
        assert weights.tolist() == expected.tolist(), (variable, year)


def test_a_dataset_keeps_its_weights():
    simulation = Microsimulation(dataset=dataset())
    assert_weighted_by_household(simulation, YEAR, HOUSEHOLD_WEIGHTS)
    grown = np.asarray(simulation.calculate("household_weight", YEAR + 1))
    assert (grown > HOUSEHOLD_WEIGHTS).all()
    assert_weighted_by_household(simulation, YEAR + 1, grown)

    simulation.subsample(n=2, seed=0)
    for year in (YEAR, YEAR + 1):
        sampled = np.asarray(simulation.calculate("household_weight", year))
        assert len(sampled) < len(HOUSEHOLD_WEIGHTS)
        assert_weighted_by_household(simulation, year, sampled)


def test_use_weights_false_gives_a_plain_array(weighted, plain):
    for variable, period, map_to in (
        ("income_tax", YEAR, None),
        ("income_tax", JUNE, None),
        ("income_tax", YEAR, "household"),
        ("region", YEAR, None),
    ):
        result = weighted.calculate(variable, period, map_to=map_to, use_weights=False)
        expected = plain.calculate(variable, period, map_to=map_to)
        assert type(result) is type(expected) is np.ndarray
        assert result.dtype == expected.dtype
        np.testing.assert_array_equal(result, expected)

    # The weights of two years differ, so their sum has no weights of its own.
    two_years = f"year:{YEAR}:2"
    with pytest.raises(ValueError, match="household_weight"):
        weighted.calculate_add("income_tax", two_years)
    np.testing.assert_array_equal(
        weighted.calculate_add("income_tax", two_years, use_weights=False),
        plain.calculate_add("income_tax", two_years),
    )


def test_a_population_adds_and_divides(weighted, plain):
    for variable, period, option in (
        ("ni_class_1_employee", YEAR, ADD),
        ("income_tax", JUNE, DIVIDE),
    ):
        result = weighted.populations["person"](variable, period, options=[option])
        expected = plain.populations["person"](variable, period, options=[option])
        assert type(result) is type(expected) is np.ndarray
        assert result.any()
        np.testing.assert_allclose(result, expected, rtol=1e-6)


def test_a_population_reads_with_use_weights(plain, monkeypatch):
    simulation = Microsimulation(situation=situation())
    calculate = Microsimulation.calculate
    passed_arguments = []

    def recording_calculate(self, *args, **kwargs):
        passed_arguments.append(kwargs)
        return calculate(self, *args, **kwargs)

    monkeypatch.setattr(Microsimulation, "calculate", recording_calculate)
    with warnings.catch_warnings():
        warnings.filterwarnings("error", message=".*unweighted")
        result = simulation.populations["person"]("income_tax", YEAR)
    monkeypatch.undo()

    np.testing.assert_array_equal(result, plain.calculate("income_tax", YEAR))
    # The first read, and those of the formulas it runs.
    assert passed_arguments[0] == {"use_weights": False, "decode_enums": False}
    assert len(passed_arguments) > 1
    assert not any("unweighted" in arguments for arguments in passed_arguments)


def test_a_formula_reads_arrays_from_other_simulations():
    """A formula uses the values of a baseline or a branch, not their weights."""
    read = {}

    class pay_in_other_simulations(Variable):
        value_type = float
        entity = Person
        definition_period = YEARLY
        label = "Pay in the baseline and in a branch"

        def formula(person, period, parameters):
            simulation = person.simulation
            branch = simulation.get_branch("copy")
            read["baseline"] = simulation.baseline.calculate(
                "employment_income", period
            )
            read["branch"] = branch.calculate("employment_income", period)
            return read["baseline"] + read["branch"]

    class adds_the_variable(Reform):
        def apply(self):
            self.add_variable(pay_in_other_simulations)

    simulation = Microsimulation(situation=situation(), reform=adds_the_variable)
    result = simulation.calculate("pay_in_other_simulations", YEAR)
    pay = [60_000, 18_000, 6_000, 0, 35_000]
    assert {name: type(values) for name, values in read.items()} == {
        "baseline": np.ndarray,
        "branch": np.ndarray,
    }
    assert read["baseline"].tolist() == read["branch"].tolist() == pay
    assert np.asarray(result).tolist() == [2 * amount for amount in pay]
    assert result.weights.tolist() == weights_of("person")


def test_a_formula_can_build_a_simulation_with_a_spending_reform():
    """A spending reform shares its increase out over all real households.

    So it needs the weighted total of the spending, also while the simulation is
    being built by a formula, whose own reads carry no weights.
    """
    spending = [5_000, 2_500, 8_000]
    people = situation()
    for household, amount in zip(people["households"].values(), spending, strict=True):
        household["dfe_education_spending"] = {YEAR: amount}
    budget = "gov.dfe.education_spending"
    unreformed = Simulation(situation=people).tax_benefit_system.parameters
    increase = 0.01  # £10 million, in the parameter's unit of £1 billion.
    reform = {
        budget: {str(YEAR): unreformed.get_child(budget)(str(YEAR)) + increase},
    }
    built = {}

    def reformed_spending():
        simulation = Microsimulation(situation=people, reform=reform)
        return np.asarray(simulation.calculate("dfe_education_spending", YEAR))

    class spending_after_a_reform(Variable):
        value_type = float
        entity = Person
        definition_period = YEARLY
        label = "Spending in a simulation that this formula builds"

        def formula(person, period, parameters):
            built["in a formula"] = reformed_spending()
            return person("age", period)

    class adds_the_variable(Reform):
        def apply(self):
            self.add_variable(spending_after_a_reform)

    simulation = Microsimulation(situation=people, reform=adds_the_variable)
    simulation.calculate("spending_after_a_reform", YEAR)
    built["outside a formula"] = reformed_spending()
    total = np.dot(spending, HOUSEHOLD_WEIGHTS)
    expected = np.array(spending) * (1 + increase * 1e9 / total)
    for place, amounts in built.items():
        np.testing.assert_allclose(amounts, expected, rtol=1e-4, err_msg=place)


def test_unweighted_still_works(weighted, plain):
    with pytest.warns(DeprecationWarning, match="use_weights=False") as caught:
        result = weighted.calculate("income_tax", YEAR, unweighted=True)
    assert caught[0].filename == __file__
    assert type(result) is np.ndarray
    np.testing.assert_array_equal(result, plain.calculate("income_tax", YEAR))
