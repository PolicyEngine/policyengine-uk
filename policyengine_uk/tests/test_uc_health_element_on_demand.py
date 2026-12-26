"""Universal Credit's health element is calculated when a year is read.

``scenarios/uc_reform.py`` gives the formula of ``uc_LCWRA_element`` the two
rates of the 2026 rebalancing. Building a simulation calculates no year of the
element, and a change made to a built simulation reaches it.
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
STATUS = "uc_receives_new_claimant_health_element"
REBALANCING = "gov.dwp.universal_credit.rebalancing"
PROTECTED_AMOUNT = f"{REBALANCING}.protected_health_element"
NEW_CLAIMANT_AMOUNT = f"{REBALANCING}.new_claimant_health_element"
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
# years when it built a simulation: the protected amount for a benefit unit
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


def assert_elements(simulation, expected, years=YEARS):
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
    assert_elements(simulation, expected, [2026])


@both_builds
@pytest.mark.parametrize("order", [YEARS, YEARS[::-1]], ids=["forwards", "backwards"])
def test_later_years_equal_the_values_calculated_at_construction(
    calculated_years, build, expected, order
):
    simulation = build()
    for year in order:
        assert year not in calculated_years
        assert_elements(simulation, expected, [year])
        assert calculated_years.count(year) == 1
        assert_elements(simulation, expected, [year])

    assert sorted(set(calculated_years) & set(YEARS)) == YEARS
    assert len([year for year in calculated_years if year in YEARS]) == len(YEARS)


@both_builds
def test_an_input_set_after_construction_reaches_the_health_element(build, expected):
    simulation = build()
    assert_elements(simulation, expected, [2026])
    award = simulation.calculate("universal_credit", 2026)[0]
    people = len(simulation.calculate("person_id"))
    simulation.set_input(FLAG, 2026, np.zeros(people, dtype=bool))

    assert not element(simulation, 2026).any()
    assert simulation.calculate("universal_credit", 2026)[0] < award
    assert_elements(simulation, expected, [2027])
    assert_elements(simulation.baseline, expected)


def neutralize_the_flag(simulation):
    class without_limited_capability(Reform):
        def apply(self):
            self.neutralize_variable(FLAG)

    simulation.apply_reform(without_limited_capability)


def change_the_protected_amount(simulation):
    simulation.apply_parameter_changes(
        {PROTECTED_AMOUNT: {"2026-01-01.2032-12-31": 500}}
    )


@pytest.mark.parametrize(
    "change,amount", [(neutralize_the_flag, 0), (change_the_protected_amount, 6_000)]
)
@pytest.mark.parametrize("read_first", [False, True])
def test_a_reform_of_a_built_simulation_reaches_the_health_element(
    change, amount, read_first
):
    simulation = household_simulation()
    if read_first:
        assert_elements(simulation, HOUSEHOLD_ELEMENT)
    change(simulation)

    assert_elements(simulation, {year: [amount] for year in YEARS})
    assert_elements(simulation.baseline, HOUSEHOLD_ELEMENT)


@pytest.mark.parametrize(
    "path,new_claimant",
    [(PROTECTED_AMOUNT, False), (NEW_CLAIMANT_AMOUNT, True)],
    ids=["protected", "new_claimant"],
)
def test_a_change_after_construction_reaches_the_health_element(path, new_claimant):
    """A reform of a built simulation gives the element the same reform gives
    at construction."""
    changes = {path: {"2028-04-06.2029-04-05": 300}}
    simulations = [
        household_simulation(scenario=Scenario(parameter_changes=changes)),
        household_simulation(),
    ]
    simulations[1].apply_parameter_changes(changes)
    for simulation in simulations:
        for year in YEARS:
            simulation.set_input(STATUS, year, [new_claimant])

    at_construction, after = (
        {year: element(simulation, year) for year in YEARS}
        for simulation in simulations
    )
    assert at_construction[2028] == pytest.approx([3_600])
    unchanged = NEW if new_claimant else EXISTING
    assert at_construction[2027] == pytest.approx([unchanged[2027]], abs=0.01)
    for year in YEARS:
        np.testing.assert_array_equal(after[year], at_construction[year])


@pytest.mark.parametrize("key", ["2028-01-01", "2028"])
@pytest.mark.parametrize(
    "path,new_claimant",
    [(PROTECTED_AMOUNT, False), (NEW_CLAIMANT_AMOUNT, True)],
    ids=["protected", "new_claimant"],
)
def test_a_single_day_key_reaches_only_the_new_claimants_amount(
    path, new_claimant, key
):
    """A ``reform=`` key for 1 January is applied after the steps that build a
    simulation. A year key reaches both amounts."""
    simulation = household_simulation(reform={path: {key: 300}})
    simulation.set_input(STATUS, 2028, [new_claimant])
    reached = new_claimant or key == "2028"
    amount = 3_600 if reached else EXISTING[2028]
    assert element(simulation, 2028) == pytest.approx([amount], abs=0.01)


def test_a_scenario_modifier_reaches_the_health_element():
    def nobody_has_limited_capability(simulation):
        for year in YEARS:
            simulation.set_input(FLAG, year, [False, False])

    simulation = household_simulation(
        scenario=Scenario(simulation_modifier=nobody_has_limited_capability)
    )

    assert_elements(simulation, {year: [0] for year in YEARS})
    assert_elements(simulation.baseline, HOUSEHOLD_ELEMENT)


def test_copies_of_a_simulation_give_the_same_health_element():
    simulation = dataset_simulation()
    branch = simulation.get_branch("later")
    branch.set_input("employment_income", 2028, np.full(len(PEOPLE), 50_000.0))

    for copy in (
        branch,
        branch.get_branch("nested"),
        simulation.clone(),
        simulation.baseline,
        simulation,
    ):
        assert_elements(copy, DATASET_ELEMENT)


def test_a_household_subset_gives_its_own_rows():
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
    assert_elements(simulation, DATASET_ELEMENT)


def test_a_subsample_keeps_the_health_element_of_its_benefit_units():
    simulation = dataset_simulation()
    simulation.subsample(n=4, seed="health element", time_period=2026)

    kept = np.asarray(simulation.populations["benunit"].ids) - 1
    assert 0 < len(kept) < 6
    expected = {year: np.array(DATASET_ELEMENT[year])[kept] for year in YEARS}
    assert_elements(simulation, expected)
    assert_elements(simulation.baseline, expected)


def test_a_new_claimant_stays_a_new_claimant():
    """One draw decides the status of every year, and the share of new
    claimants never falls."""
    benefit_units = 400
    columns = {}
    for year in YEARS:
        for name in (
            "person_id",
            "person_benunit_id",
            "person_household_id",
            "benunit_id",
            "household_id",
        ):
            columns[f"{name}__{year}"] = np.arange(benefit_units)
        columns[f"age__{year}"] = np.full(benefit_units, 40)
        columns[f"{FLAG}__{year}"] = np.ones(benefit_units, dtype=bool)
        columns[f"household_weight__{year}"] = np.ones(benefit_units)
    simulation = Microsimulation(dataset=pd.DataFrame(columns))

    paid_new_rate = np.array(
        [np.isclose(element(simulation, year), NEW[year], atol=0.01) for year in YEARS]
    )
    assert 0 < paid_new_rate[0].sum() < paid_new_rate[-1].sum() < benefit_units
    assert not (paid_new_rate[:-1] & ~paid_new_rate[1:]).any()


@pytest.mark.parametrize("new_claimant", [False, True])
def test_an_entered_health_element_keeps_todays_result(
    new_claimant,
):
    """An element entered for a year the rebalancing is active is paid at the
    year's protected or new claimants' amount, and is still an entry."""
    entered = situation()
    entered["people"]["claimant"][FLAG] = {year: False for year in YEARS}
    entered["benunits"]["benunit"][ELEMENT] = {2026: 1_234, 2027: 0}
    entered["benunits"]["benunit"][STATUS] = {2026: new_claimant}
    simulation = Simulation(situation=entered)

    amount = (NEW if new_claimant else EXISTING)[2026]
    assert_elements(
        simulation, {2026: [amount], 2027: [0], 2028: [0]}, range(2026, 2029)
    )
    benefit_unit = simulation.populations["benunit"]
    for year, is_entry in ((2026, True), (2027, True), (2028, False)):
        supplied = supplied_input(benefit_unit, ELEMENT, period_(year))
        assert (supplied is not None) == is_entry, year


def test_an_element_set_after_construction_is_used_as_given():
    simulation = household_simulation()
    simulation.set_input(ELEMENT, 2028, [1_234.0])

    assert element(simulation, 2028) == pytest.approx([1_234])
    others = [year for year in YEARS if year != 2028]
    assert_elements(simulation, HOUSEHOLD_ELEMENT, others)
    assert_elements(simulation.baseline, HOUSEHOLD_ELEMENT)


def test_applying_the_rebalancing_again_recalculates_the_element():
    simulation = household_simulation()
    assert_elements(simulation, HOUSEHOLD_ELEMENT)
    award = simulation.calculate("universal_credit", 2026)[0]
    parameters = simulation.tax_benefit_system.parameters
    parameters.get_child(PROTECTED_AMOUNT).update(
        period=period_("year:2026:1"), value=500
    )
    simulation.tax_benefit_system.reset_parameter_caches()
    add_universal_credit_reform(simulation)

    assert element(simulation, 2026) == pytest.approx([6_000])
    increase = 6_000 - EXISTING[2026]
    assert simulation.calculate("universal_credit", 2026)[0] == pytest.approx(
        award + increase, abs=0.01
    )
