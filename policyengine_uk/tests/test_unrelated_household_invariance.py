"""No household's result depends on what an unrelated household was given.

Every variable is entered for a neighbour, a group at a time, and every
variable is compared for the households beside it. The exceptions are listed
by name below. A variable that starts to fail breaks this test, and so does a
listed one that stops failing, so the lists can only shrink.

To find the input behind a failure, call ``changed_outputs`` with part of the
group it was in.
"""

import datetime
import warnings
from functools import cache

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

YEAR = 2026
MONTH = f"{YEAR}-06"

# Outputs that rank or share out the whole population, so they are meant to
# depend on who else is simulated.
DEPEND_ON_THE_POPULATION = {
    "household_income_decile",
    "household_income_decile_ahc",
    "household_wealth_decile",
    "in_relative_poverty_ahc",
    "in_relative_poverty_bhc",
    "income_decile",
}

# Known failures (#3350): inputs that, given to a neighbour, change another
# household. Remove a name when it is fixed.
KNOWN_FAILURES = set()

# Not compared: each measures a change by simulating again, which takes most
# of the time a full comparison would.
SLOW_OUTPUTS = {
    "cliff_gap",
    "income_elasticity_lsr",
    "is_on_cliff",
    "marginal_tax_rate",
    "marginal_tax_rate_wrt_employer_cost",
    "relative_capital_gains_mtr_change",
    "relative_income_change",
    "relative_wage_change",
    "substitution_elasticity_lsr",
}

# Not entered: identifiers, and inputs that raise an error unless other inputs
# go with them, which stops the whole simulation.
NOT_ENTERED = {
    "benunit_id",
    "household_id",
    "person_benunit_id",
    "person_benunit_role",
    "person_household_id",
    "person_household_role",
    "person_id",
    # Needs housing_benefit_pre_benefit_cap.
    "benefit_cap_welfare_benefits",
    # Has to agree with age.
    "date_of_birth",
    # Each needs the other.
    "state_pension_addon_weekly_base",
    "state_pension_flat_share",
}


def home(people, **household):
    return people, household


HOMES = [
    home(
        [
            dict(age=34, employment_income=14_000, is_disabled_for_benefits=True),
            dict(age=9),
            dict(age=2),
        ],
        region="NORTH_WEST",
        tenure_type="RENT_PRIVATELY",
        rent=8_400,
        council_tax=1_500,
        bus_fare_spending_reported=300,
    ),
    home(
        [
            dict(age=41, employment_income=62_000, childcare_expenses=3_000),
            dict(age=39, self_employment_income=-900),
            dict(age=17),
        ],
        region="SCOTLAND",
        tenure_type="OWNED_WITH_MORTGAGE",
        council_tax=2_200,
        main_residence_value=250_000,
        electricity_consumption=900,
    ),
    home(
        [
            dict(age=82, state_pension_reported=9_000),
            dict(age=78, savings_interest_income=400),
        ],
        region="WALES",
        tenure_type="RENT_FROM_COUNCIL",
        rent=5_200,
        council_tax=1_300,
    ),
    home(
        [
            dict(age=52, employment_income=140_000, dividend_income=20_000),
            dict(age=50, carers_allowance_reported=4_000, care_hours=40),
        ],
        region="NORTHERN_IRELAND",
        tenure_type="OWNED_OUTRIGHT",
        domestic_rates=1_100,
        main_residence_value=900_000,
    ),
    home([dict(age=30)]),
]

NEIGHBOURS = [
    home(
        [dict(age=36, employment_income=20_000), dict(age=35), dict(age=6)],
        region="LONDON",
        tenure_type="RENT_PRIVATELY",
        rent=7_000,
        council_tax=1_500,
    ),
    home([dict(age=81, state_pension_reported=8_000)], region="SCOTLAND"),
]


@pytest.fixture(scope="module", autouse=True)
def release_caches():
    # Drop the cached system and results once this module's tests are done.
    yield
    variables.cache_clear()
    with_nothing_entered.cache_clear()


@cache
def variables():
    return CountryTaxBenefitSystem().variables


def period_for(variable):
    return MONTH if variable.definition_period == "month" else YEAR


def value_to_enter(variable):
    if variable.value_type is bool:
        return not variable.default_value
    if variable.value_type is float:
        return 1_000.0
    if variable.value_type is int:
        return 1
    if variable.value_type is datetime.date:
        return "1990-01-01"
    if variable.value_type is str:
        return "x"
    return next(
        option.name
        for option in variable.possible_values
        if option.name != variable.default_value.name
    )


def simulate(entered=(), values=None):
    situation = {"people": {}, "benunits": {}, "households": {}}
    for number, (people, household) in enumerate(HOMES + NEIGHBOURS):
        members = [f"person_{number}_{index}" for index in range(len(people))]
        given = {"people": {}, "benunits": {}, "households": {}}
        if number >= len(HOMES):
            for name in entered:
                variable = variables()[name]
                given[variable.entity.plural][name] = {
                    period_for(variable): (values or {}).get(
                        name, value_to_enter(variable)
                    )
                }

        def dated(inputs):
            return {name: {YEAR: value} for name, value in inputs.items()}

        for member, inputs in zip(members, people):
            situation["people"][member] = {**dated(inputs), **given["people"]}
        situation["benunits"][f"family_{number}"] = {
            "members": members,
            **given["benunits"],
        }
        situation["households"][f"home_{number}"] = {
            "members": members,
            **dated(household),
            **given["households"],
        }
    simulation = Simulation(situation=situation)
    counts = {
        "person": sum(len(people) for people, _ in HOMES),
        "benunit": len(HOMES),
        "household": len(HOMES),
    }
    return {
        name: np.asarray(simulation.calculate(name, period_for(variable)))[
            : counts[variable.entity.key]
        ]
        for name, variable in variables().items()
        if name not in SLOW_OUTPUTS
    }


@cache
def with_nothing_entered():
    return simulate()


def changed_outputs(entered, values=None):
    """The outputs of the first homes that differ once ``entered`` is given to
    their neighbours."""
    changed = set()
    beside = simulate(entered, values)
    for name, expected in with_nothing_entered().items():
        actual = beside[name]
        if expected.dtype.kind in "fiu":
            same = np.allclose(
                actual.astype(float),
                expected.astype(float),
                rtol=1e-5,
                atol=0.006,
                equal_nan=True,
            )
        else:
            same = (actual == expected).all()
        if not same:
            changed.add(name)
    return changed


# The number of groups, for variables without a formula and with one.
GROUPS = {False: 1, True: 3}


def names_to_enter(with_formula):
    return sorted(
        name
        for name, variable in variables().items()
        if name not in NOT_ENTERED | KNOWN_FAILURES
        and variable.is_input_variable() != with_formula
    )


@pytest.mark.parametrize(
    "with_formula, group",
    [(formula, group) for formula, count in GROUPS.items() for group in range(count)],
)
def test_neighbours_inputs_change_nothing(with_formula, group):
    names = names_to_enter(with_formula)[group :: GROUPS[with_formula]]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        changed = changed_outputs(names)
    assert changed <= DEPEND_ON_THE_POPULATION


def test_population_outputs_still_depend_on_the_population():
    # Rich neighbours who count a hundredfold put everyone else at the bottom.
    # Remove a name from DEPEND_ON_THE_POPULATION once nothing changes it.
    rich = dict.fromkeys(["employment_income", "main_residence_value"], 1_000_000.0)
    rich["household_weight"] = 100.0
    assert changed_outputs(rich, values=rich) == DEPEND_ON_THE_POPULATION


def test_known_failures_still_fail():
    fixed = {
        name
        for name in KNOWN_FAILURES
        if changed_outputs([name]) <= DEPEND_ON_THE_POPULATION
    }
    assert not fixed, "Remove these from KNOWN_FAILURES"


def test_the_lists_name_real_variables():
    listed = DEPEND_ON_THE_POPULATION | KNOWN_FAILURES | SLOW_OUTPUTS | NOT_ENTERED
    assert listed <= set(variables())
