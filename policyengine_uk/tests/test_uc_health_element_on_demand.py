"""Universal Credit's health element is calculated when a year is first read.

A simulation sets ``uc_LCWRA_element`` for each year from 2026 to 2032 (see
``scenarios/uc_reform.py``). It calculates a year's value the first time
something reads that year, and the value is the one the simulation had when it
was built, whatever changes afterwards.
"""

import numpy as np
import pandas as pd
import pytest
from policyengine_core.periods import period as period_
from policyengine_core.reforms import Reform
from policyengine_core.simulations import Simulation as CoreSimulation

from policyengine_uk import Microsimulation, Scenario, Simulation
from policyengine_uk.scenarios.uc_reform import (
    REBALANCING_YEARS,
    add_universal_credit_reform,
)
from policyengine_uk.utils.household_subset import household_subset
from policyengine_uk.utils.supplied_inputs import supplied_input

pytestmark = [
    pytest.mark.usefixtures("cloned_uk_tax_benefit_system"),
    pytest.mark.filterwarnings("ignore:Unmarked input DataFrame"),
    pytest.mark.filterwarnings("ignore:Dataset-built Microsimulation"),
]

ELEMENT = "uc_LCWRA_element"
FLAG = "uc_limited_capability_for_WRA"
YEARS = list(REBALANCING_YEARS)

# (benefit unit, age in 2026, first year with limited capability, last year
# with it, yearly earnings) for each person.
PEOPLE = [
    (1, 30, 2026, 2032, 0),
    (2, 45, None, None, 12_000),
    (3, 38, 2026, 2032, 0),
    (3, 36, None, None, 9_000),
    (4, 50, 2028, 2032, 0),
    (5, 64, 2026, 2029, 0),
    (6, 34, None, None, 15_000),
    (6, 8, 2026, 2032, 0),
]

# Values recorded from policyengine-uk 90250dbc1, which calculated all seven
# years when it built the simulation: the protected amount for a benefit unit
# with an existing claim, and the new claimants' amount.
EXISTING = {
    2026: 5157.60,
    2027: 5305.24,
    2028: 5451.17,
    2029: 5529.65,
    2030: 5651.32,
    2031: 5764.33,
    2032: 5879.62,
}
NEW = {
    2026: 2607.12,
    2027: 2607.12,
    2028: 2607.12,
    2029: 2607.12,
    2030: 2664.48,
    2031: 2717.77,
    2032: 2772.12,
}
# Which benefit units have the element each year. The seeded draw makes the
# third a new claimant in every year.
DATASET_ELEMENT = {
    year: [
        EXISTING[year],
        0,
        NEW[year],
        EXISTING[year] if year >= 2028 else 0,
        EXISTING[year] if year <= 2029 else 0,
        0,
    ]
    for year in YEARS
}
HOUSEHOLD_ELEMENT = {year: [EXISTING[year]] for year in YEARS}


def dataset():
    benefit_unit, age, first_year, last_year, earnings = map(list, zip(*PEOPLE))
    columns = {}
    for year in YEARS:
        columns[f"person_id__{year}"] = np.arange(1, len(PEOPLE) + 1)
        for name in (
            "person_benunit_id",
            "person_household_id",
            "benunit_id",
            "household_id",
        ):
            columns[f"{name}__{year}"] = benefit_unit
        columns[f"age__{year}"] = [years + year - 2026 for years in age]
        columns[f"{FLAG}__{year}"] = [
            first is not None and first <= year <= last
            for first, last in zip(first_year, last_year)
        ]
        columns[f"employment_income__{year}"] = np.array(earnings, dtype=float)
        columns[f"household_weight__{year}"] = np.ones(len(PEOPLE))
    return pd.DataFrame(columns)


def situation():
    return {
        "people": {
            "claimant": {
                "age": {year: 40 + year - 2026 for year in YEARS},
                FLAG: {year: True for year in YEARS},
            },
            "partner": {
                "age": {year: 38 + year - 2026 for year in YEARS},
                "employment_income": {year: 9_000 for year in YEARS},
            },
        },
        "benunits": {"benunit": {"members": ["claimant", "partner"]}},
        "households": {"household": {"members": ["claimant", "partner"]}},
    }


def dataset_simulation(**options):
    return Microsimulation(dataset=dataset(), **options)


def household_simulation(**options):
    return Simulation(situation=situation(), **options)


BUILDS = {
    "dataset": (dataset_simulation, DATASET_ELEMENT),
    "household": (household_simulation, HOUSEHOLD_ELEMENT),
}
both_builds = pytest.mark.parametrize(
    "build,expected", BUILDS.values(), ids=BUILDS.keys()
)


def element(simulation, year):
    return np.asarray(simulation.calculate(ELEMENT, year), dtype=float)


def assert_as_built(simulation, expected, years=YEARS):
    for year in years:
        np.testing.assert_allclose(
            element(simulation, year), expected[year], atol=0.01, err_msg=str(year)
        )


@pytest.fixture
def calculated_years(monkeypatch):
    """The year of each call of the health element's formula, in every
    simulation, in the order they are made."""
    years = []
    run_formula = CoreSimulation._run_formula

    def record_year(simulation, variable, population, period):
        if variable.name == ELEMENT:
            years.append(period.start.year)
        return run_formula(simulation, variable, population, period)

    monkeypatch.setattr(CoreSimulation, "_run_formula", record_year)
    return years


@pytest.mark.parametrize(
    "build", [dataset_simulation, household_simulation], ids=["dataset", "household"]
)
@pytest.mark.parametrize(
    "options",
    [{}, {"reform": {"gov.hmrc.income_tax.rates.uk[0].rate": {"2026": 0.21}}}],
    ids=["current_law", "reform"],
)
def test_building_a_simulation_calculates_no_health_element(
    calculated_years, build, options
):
    build(**options)

    assert calculated_years == []


@both_builds
def test_reading_2026_leaves_later_years_uncalculated(
    calculated_years, build, expected
):
    simulation = build()
    simulation.calculate("household_net_income", 2026)
    simulation.calculate("universal_credit", 2026)

    assert [year for year in calculated_years if year in YEARS] == [2026]
    assert_as_built(simulation, expected, [2026])


@both_builds
@pytest.mark.parametrize("order", [YEARS, YEARS[::-1]], ids=["forwards", "backwards"])
def test_later_years_equal_the_values_calculated_at_construction(
    calculated_years, build, expected, order
):
    simulation = build()
    for year in order:
        assert year not in calculated_years
        assert_as_built(simulation, expected, [year])
        assert calculated_years.count(year) == 1
        assert_as_built(simulation, expected, [year])

    assert sorted(set(calculated_years) & set(YEARS)) == YEARS
    assert len([year for year in calculated_years if year in YEARS]) == len(YEARS)


@both_builds
def test_an_input_set_after_construction_leaves_the_health_element_as_built(
    build, expected
):
    simulation = build()
    people = len(simulation.calculate("person_id"))
    for year in YEARS:
        simulation.set_input(FLAG, year, np.zeros(people, dtype=bool))

    assert_as_built(simulation, expected)


def neutralize_the_flag(simulation):
    class without_limited_capability(Reform):
        def apply(self):
            self.neutralize_variable(FLAG)

    simulation.apply_reform(without_limited_capability)


def edit_the_amounts(simulation):
    rebalancing = (
        simulation.tax_benefit_system.parameters.gov.dwp.universal_credit.rebalancing
    )
    for amount in (
        rebalancing.protected_health_element,
        rebalancing.new_claimant_health_element,
    ):
        amount.update(period=period_("year:2026:10"), value=1)
    simulation.tax_benefit_system.reset_parameter_caches()
    simulation.drop_computed_arrays()


def switch_the_rebalancing_off(simulation):
    rebalancing = (
        simulation.tax_benefit_system.parameters.gov.dwp.universal_credit.rebalancing
    )
    rebalancing.active.update(period=period_("year:2026:10"), value=False)
    simulation.tax_benefit_system.reset_parameter_caches()
    simulation.drop_computed_arrays()


@pytest.mark.parametrize(
    "change", [neutralize_the_flag, edit_the_amounts, switch_the_rebalancing_off]
)
@pytest.mark.parametrize("changes_baseline", [False, True], ids=["run", "baseline"])
def test_a_change_after_construction_leaves_the_health_element_as_built(
    change, changes_baseline
):
    simulation = household_simulation()
    change(simulation.baseline if changes_baseline else simulation)

    assert_as_built(simulation, HOUSEHOLD_ELEMENT)
    assert_as_built(simulation.baseline, HOUSEHOLD_ELEMENT)


def test_a_reform_given_at_construction_sets_the_amounts():
    simulation = household_simulation(
        reform={
            "gov.dwp.universal_credit.rebalancing.protected_health_element": {
                "2028-04-01.2029-03-31": 500
            }
        }
    )

    assert element(simulation, 2028) == pytest.approx([6_000])
    assert_as_built(simulation, HOUSEHOLD_ELEMENT, [2026, 2027])
    assert_as_built(simulation.baseline, HOUSEHOLD_ELEMENT)


def test_a_scenario_modifier_leaves_the_health_element_as_built():
    def modifier(simulation):
        switch_the_rebalancing_off(simulation)
        for year in YEARS:
            simulation.set_input(FLAG, year, [False, False])

    simulation = household_simulation(scenario=Scenario(simulation_modifier=modifier))

    assert_as_built(simulation, HOUSEHOLD_ELEMENT)
    assert_as_built(simulation.baseline, HOUSEHOLD_ELEMENT)


def test_copies_of_a_simulation_read_the_same_values(calculated_years):
    simulation = dataset_simulation()
    branch = simulation.get_branch("later")
    branch.set_input("employment_income", 2028, np.full(len(PEOPLE), 50_000.0))
    clone = simulation.clone()

    assert_as_built(branch, DATASET_ELEMENT)
    assert_as_built(clone, DATASET_ELEMENT)
    assert_as_built(branch.get_branch("nested"), DATASET_ELEMENT)
    assert_as_built(simulation.baseline, DATASET_ELEMENT)
    assert_as_built(simulation, DATASET_ELEMENT)
    assert len([year for year in calculated_years if year in YEARS]) == len(YEARS)


def test_a_household_subset_reads_its_own_rows():
    simulation = dataset_simulation()
    benefit_unit = np.array([person[0] for person in PEOPLE])
    in_some = np.isin(benefit_unit, [3, 5, 6])

    for year in (2029, 2030):
        third, _, fifth = (DATASET_ELEMENT[year][unit - 1] for unit in (3, 4, 5))
        with household_subset(simulation, "some", in_some) as some:
            in_one = benefit_unit[in_some] == 5
            with household_subset(some.simulation, "one", in_one) as one:
                assert element(one.simulation, year) == pytest.approx([fifth], abs=0.01)
            assert element(some.simulation, year) == pytest.approx(
                [third, fifth, 0], abs=0.01
            )
    assert_as_built(simulation, DATASET_ELEMENT)


def test_the_health_element_stays_the_models_own_value():
    simulation = household_simulation()
    benefit_units = simulation.populations["benunit"]

    assert ELEMENT in simulation.input_variables
    for year in YEARS:
        assert supplied_input(benefit_units, ELEMENT, period_(year)) is None
        np.testing.assert_allclose(
            simulation.get_array(ELEMENT, year), HOUSEHOLD_ELEMENT[year], atol=0.01
        )
        assert supplied_input(benefit_units, ELEMENT, period_(year)) is None
    simulation.reset_calculations()
    assert_as_built(simulation, HOUSEHOLD_ELEMENT)


def test_a_health_element_set_for_a_waiting_year_is_used():
    simulation = household_simulation()
    benefit_units = simulation.populations["benunit"]

    simulation.set_input(ELEMENT, 2028, [1_234.0])

    assert element(simulation, 2028) == pytest.approx([1_234])
    assert supplied_input(benefit_units, ELEMENT, period_(2028)) is not None
    others = [year for year in YEARS if year != 2028]
    assert_as_built(simulation, HOUSEHOLD_ELEMENT, others)
    assert_as_built(simulation.baseline, HOUSEHOLD_ELEMENT)


def test_deleting_a_waiting_year_returns_it_to_the_formula():
    simulation = dataset_simulation()
    formula_amount = (
        12
        * simulation.tax_benefit_system.parameters(
            "2028"
        ).gov.dwp.universal_credit.elements.disabled.amount
    )

    simulation.delete_arrays(ELEMENT, 2028)
    simulation.delete_arrays(ELEMENT, "2029-05")

    np.testing.assert_allclose(
        element(simulation, 2028),
        [formula_amount if amount else 0 for amount in DATASET_ELEMENT[2028]],
    )
    assert_as_built(
        simulation, DATASET_ELEMENT, [year for year in YEARS if year != 2028]
    )


def test_applying_the_scenario_again_uses_the_changed_status():
    simulation = household_simulation()
    status = "uc_receives_new_claimant_health_element"
    simulation.set_input(status, 2029, [True])

    assert_as_built(simulation, HOUSEHOLD_ELEMENT, [2029])
    add_universal_credit_reform(simulation)

    assert element(simulation, 2029) == pytest.approx([NEW[2029]], abs=0.01)
    assert_as_built(
        simulation, HOUSEHOLD_ELEMENT, [year for year in YEARS if year != 2029]
    )


def test_exports_keep_the_health_element_of_every_year():
    simulation = household_simulation()

    supplied = simulation.to_input_dataframe()
    every_value = simulation.to_input_dataframe(include_computed_variables=True)

    for year in YEARS:
        assert f"{ELEMENT}__{year}" not in supplied
        np.testing.assert_allclose(
            every_value[f"{ELEMENT}__{year}"], EXISTING[year], atol=0.01
        )


def test_a_subsample_keeps_the_health_element_of_its_benefit_units():
    simulation = dataset_simulation()
    simulation.set_input(FLAG, 2030, np.zeros(len(PEOPLE), dtype=bool))
    simulation.subsample(n=4, seed="health element", time_period=2026)

    kept = np.asarray(simulation.populations["benunit"].ids) - 1
    assert 0 < len(kept) < 6
    for sampled in (simulation, simulation.baseline):
        for year in YEARS:
            np.testing.assert_allclose(
                element(sampled, year),
                np.array(DATASET_ELEMENT[year])[kept],
                atol=0.01,
            )


def test_a_traced_simulation_records_what_the_health_element_reads():
    simulation = household_simulation(trace=True)
    simulation.calculate(ELEMENT, 2026)

    read = {
        child.name
        for tree in simulation.tracer.trees
        for node in _nodes(tree)
        if node.name == ELEMENT
        for child in node.children
    }
    assert FLAG in read


def _nodes(tree):
    yield tree
    for child in tree.children:
        yield from _nodes(child)
