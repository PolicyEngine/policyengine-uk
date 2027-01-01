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
# Entries for YEAR carry into this one by another route.
NEXT_YEAR = YEAR + 1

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
    # Results the model works out for one month and refuses as inputs.
    "uc_first_reclaim_pre_benefit_cap",
    "uc_first_reclaim_supported",
    "uc_first_reclaim_surplus",
    # Has to agree with age.
    "date_of_birth",
}


# Inputs refused without each other, entered in one group.
ENTERED_TOGETHER = {
    "benefit_cap_welfare_benefits",
    "housing_benefit_pre_benefit_cap",
    "state_pension_addon_weekly_base",
    "state_pension_flat_share",
}

# Entered for YEAR and compared a year later: inputs that a formula carries
# forward or pays once, and some that core carries.
CARRIED = [
    "brma",
    "child_benefit",
    "current_education",
    "employment_income",
    "in_HE",
    "is_disabled_for_benefits",
    "ni_class_4_losses_brought_forward",
    "pension_credit",
    "personal_allowance",
    "pip_dl_category",
    "pip_m_category",
    "region",
    "rent",
    "state_pension_reported",
    "trading_loss",
    "uc_LCWRA_element",
    "uc_receives_new_claimant_health_element",
]


def home(people, **household):
    """``household`` can hold inputs of the family too."""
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
    # Awards, studies and journeys that a formula takes another route for once
    # anyone has a newer input.
    home(
        [
            dict(age=40, pip_dl_category="ENHANCED", pip_m_points={2024: 12}),
            dict(age=9, dla_sc_category="HIGHER", dla_m_category="HIGHER"),
        ],
        region="SCOTLAND",
        uc_receives_new_claimant_health_element={2025: True},
    ),
    home(
        [
            dict(age=48, employment_income=30_000),
            dict(
                age=19,
                current_education="TERTIARY",
                maintenance_loan_has_sponsor=True,
                maintenance_loan_sponsor_income=30_000,
                local_bus_trips=200,
            ),
        ],
        region="NORTH_WEST",
    ),
    home(
        [
            dict(
                age=45,
                pip_dl_category={2024: "STANDARD"},
                bsp_add_calculated_award=True,
                bsp_initial_payment_year={2024: YEAR},
                bsp_initial_payment_rate={2024: "HIGHER"},
                bsp_standard_instalments={2024: 6},
                bsp_higher_instalments={2024: 0},
                bsp_instalments_received_before_year={2024: 0},
                self_employment_income=20_000,
                trading_loss={2024: 5_000},
            )
        ],
        region={2024: "WALES"},
        tenure_type="RENT_PRIVATELY",
        rent=9_000,
    ),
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


def period_for(variable, year=YEAR):
    return f"{year}-06" if variable.definition_period == "month" else year


def value_to_enter(variable):
    if variable.name == "state_pension_flat_share":
        return 0.5
    if variable.value_type is bool:
        return not variable.default_value
    if variable.value_type is float:
        # A share or rate of 1,000 overflows where a response is its exponential.
        return 0.5 if variable.unit == "/1" else 1_000.0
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


def simulate(entered=(), values=None, read=YEAR):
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
            return {
                name: value if isinstance(value, dict) else {YEAR: value}
                for name, value in inputs.items()
            }

        shared = {"benunits": {}, "households": {}}
        for name, value in dated(household).items():
            shared[variables()[name].entity.plural][name] = value

        for member, inputs in zip(members, people):
            situation["people"][member] = {**dated(inputs), **given["people"]}
        situation["benunits"][f"family_{number}"] = {
            "members": members,
            **shared["benunits"],
            **given["benunits"],
        }
        situation["households"][f"home_{number}"] = {
            "members": members,
            **shared["households"],
            **given["households"],
        }
    simulation = Simulation(situation=situation)
    counts = {
        "person": sum(len(people) for people, _ in HOMES),
        "benunit": len(HOMES),
        "household": len(HOMES),
    }
    return {
        name: np.asarray(simulation.calculate(name, period_for(variable, read)))[
            : counts[variable.entity.key]
        ]
        for name, variable in variables().items()
        if name not in SLOW_OUTPUTS
    }


@cache
def with_nothing_entered(read=YEAR):
    return simulate(read=read)


def changed_outputs(entered, values=None, read=YEAR):
    """The outputs of the first homes for the year ``read`` that differ once
    their neighbours are given ``entered`` for YEAR."""
    changed = set()
    beside = simulate(entered, values, read)
    for name, expected in with_nothing_entered(read).items():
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
GROUPS = {False: 1, True: 5}


def names_to_enter(with_formula):
    return sorted(
        name
        for name, variable in variables().items()
        if name not in NOT_ENTERED | KNOWN_FAILURES | ENTERED_TOGETHER
        and variable.is_input_variable() != with_formula
    )


@pytest.mark.parametrize(
    "with_formula, group",
    [(formula, group) for formula, count in GROUPS.items() for group in range(count)],
)
def test_neighbours_inputs_change_nothing(with_formula, group):
    names = names_to_enter(with_formula)[group :: GROUPS[with_formula]]
    if with_formula and group == 0:
        names += sorted(ENTERED_TOGETHER)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        changed = changed_outputs(names)
    assert changed <= DEPEND_ON_THE_POPULATION


def test_neighbours_inputs_change_nothing_a_year_later():
    assert changed_outputs(CARRIED, read=NEXT_YEAR) <= DEPEND_ON_THE_POPULATION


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
    lists = (
        DEPEND_ON_THE_POPULATION,
        KNOWN_FAILURES,
        SLOW_OUTPUTS,
        NOT_ENTERED,
        ENTERED_TOGETHER,
        CARRIED,
    )
    assert set().union(*lists) <= set(variables())
