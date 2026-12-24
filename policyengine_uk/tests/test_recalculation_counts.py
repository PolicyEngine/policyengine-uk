"""A current-law run recalculates no more often than its recorded limits.

Some formulas compare what a household would pay under other inputs: whether
a couple gains from a Marriage Allowance election, whether a landlord gains
from the property allowance, what a claimant's tax would be without earnings.
Each comparison calculates part of the model again in a branch, a temporary
copy of the simulation made with ``Simulation.get_branch``. Branches made
inside other branches multiply, and most of a run's time can go on them. This
test counts them, because a count, unlike a time, is the same on every
machine.
"""

from collections import Counter

import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

YEAR = 2026

# The most branches of each name that building the simulation below and
# calculating OUTPUT_VARIABLES may make. A name not listed may make none.
#
# If this test fails, first look for a way to calculate less: share one
# calculation between the formulas that need it, or keep the new one out of
# the branches that would repeat it. Raise a limit only when a rule needs the
# extra calculation, and say why in the pull request. Lower it when a change
# makes fewer.
RECALCULATION_LIMITS = {
    # Weighing a couple's Marriage Allowance election: the couples'
    # households, then their tax in the three cases compared.
    "electing_households": 9,
    "marriage_allowance_cases": 13,
    # Weighing a landlord's property allowance against their loan interest:
    # the landlords' households, then their tax on each route.
    "property_allowance_households": 7,
    "property_allowance_used": 4,
    "property_allowance_not_used": 4,
    # Tax with some of everyone's income set to nil, for means tests.
    "means_test_adjusted_inputs": 3,
    # Whether a Universal Credit claimant's non-dependants get Pension Credit.
    "uc_non_dep_pension_credit": 1,
}

# The variables policyengine.py's UK model calculates in every run, by entity
# and in its order (``entity_variables`` in its
# tax_benefit_models/uk/model.py).
OUTPUT_VARIABLES = {
    "person": [
        "person_id",
        "benunit_id",
        "household_id",
        "person_weight",
        "age",
        "gender",
        "is_male",
        "is_adult",
        "is_SP_age",
        "is_child",
        "employment_income",
        "self_employment_income",
        "pension_income",
        "private_pension_income",
        "savings_interest_income",
        "dividend_income",
        "property_income",
        "total_income",
        "earned_income",
        "universal_credit",
        "child_benefit",
        "pension_credit",
        "income_support",
        "working_tax_credit",
        "child_tax_credit",
        "state_pension",
        "income_tax",
        "national_insurance",
        "ni_employer",
    ],
    "benunit": [
        "benunit_id",
        "benunit_weight",
        "family_type",
        "universal_credit",
        "child_benefit",
        "pension_credit",
        "income_support",
        "tax_credits",
        "working_tax_credit",
        "child_tax_credit",
    ],
    "household": [
        "household_id",
        "household_weight",
        "household_count_people",
        "household_net_income",
        "household_income_decile",
        "household_wealth_decile",
        "hbai_household_net_income",
        "equiv_hbai_household_net_income",
        "household_market_income",
        "household_gross_income",
        "household_benefits",
        "household_tax",
        "vat",
        "fuel_duty",
        "rent",
        "council_tax",
        "tenure_type",
        "in_poverty_bhc",
        "in_poverty_ahc",
        "in_relative_poverty_bhc",
        "in_relative_poverty_ahc",
    ],
}

SOCIAL_RENT = {"rent": 9_000, "tenure_type": "RENT_FROM_COUNCIL"}

# Each household's families, as their members and whether they are a married
# couple, and the household's own inputs. Between them they need every
# comparison in RECALCULATION_LIMITS.
HOUSEHOLDS = {
    "single_worker": (
        [({"adult": {"age": 30, "employment_income": 28_000}}, False)],
        {},
    ),
    "single_unemployed_renter": ([({"adult": {"age": 45}}, False)], SOCIAL_RENT),
    "single_trader": (
        [({"adult": {"age": 50, "self_employment_income": 15_000}}, False)],
        {"council_tax": 1_500},
    ),
    "lone_parent_renter": (
        [
            (
                {
                    "parent": {"age": 35, "employment_income": 12_000},
                    "child": {"age": 6},
                },
                False,
            )
        ],
        SOCIAL_RENT,
    ),
    "one_earner_family": (
        [
            (
                {
                    "earner": {"age": 38, "employment_income": 40_000},
                    "spouse": {"age": 36},
                    "older_child": {"age": 8},
                    "younger_child": {"age": 4},
                },
                True,
            )
        ],
        {},
    ),
    # The lower earner gives up part of their allowance.
    "couple_transferring_allowance": (
        [
            (
                {
                    "higher_earner": {"age": 40, "employment_income": 30_000},
                    "lower_earner": {"age": 40, "employment_income": 5_000},
                },
                True,
            )
        ],
        {},
    ),
    # Profits within the property allowance, with loan interest to relieve
    # instead: the landlord's choice is weighed on tax.
    "landlord_couple": (
        [
            (
                {
                    "landlord": {
                        "age": 50,
                        "employment_income": 30_000,
                        "property_income": 900,
                        "property_finance_costs": 2_000,
                    },
                    "spouse": {"age": 50, "employment_income": 6_000},
                },
                True,
            )
        ],
        {},
    ),
    "working_pensioner_couple": (
        [
            (
                {
                    "employee": {
                        "age": 70,
                        "employment_income": 14_000,
                        "state_pension_reported": 8_000,
                    },
                    "trader": {
                        "age": 69,
                        "self_employment_income": 3_000,
                        "state_pension_reported": 5_000,
                    },
                },
                True,
            )
        ],
        {"council_tax": 1_500, **SOCIAL_RENT},
    ),
    "working_pensioner_with_savings": (
        [
            (
                {
                    "adult": {
                        "age": 75,
                        "employment_income": 2_000,
                        "private_pension_income": 6_000,
                        "savings_interest_income": 2_000,
                        "state_pension_reported": 9_000,
                    }
                },
                False,
            )
        ],
        {"council_tax": 1_200, **SOCIAL_RENT},
    ),
    "renter_with_adult_child": (
        [
            ({"parent": {"age": 55, "employment_income": 9_000}}, False),
            ({"adult_child": {"age": 24, "employment_income": 11_000}}, False),
        ],
        {"council_tax": 1_500, **SOCIAL_RENT},
    ),
}


def described_households():
    """HOUSEHOLDS as one situation, each input given for YEAR."""

    def for_year(inputs):
        return {variable: {YEAR: value} for variable, value in inputs.items()}

    situation = {"people": {}, "benunits": {}, "households": {}}
    for household, (families, household_inputs) in HOUSEHOLDS.items():
        everyone = []
        for number, (family, married) in enumerate(families):
            members = [f"{household}_{role}" for role in family]
            for member, person_inputs in zip(members, family.values()):
                situation["people"][member] = for_year(person_inputs)
            situation["benunits"][f"{household}_family_{number}"] = {
                "members": members,
                **for_year({"is_married": married}),
            }
            everyone += members
        situation["households"][household] = {
            "members": everyone,
            **for_year(household_inputs),
        }
    return situation


def test_a_current_law_run_stays_within_its_recalculation_limits(monkeypatch):
    made = Counter()
    get_branch = Simulation.get_branch

    def counted_get_branch(simulation, name="branch", *arguments, **options):
        # Formulas add underscores to a name already in use.
        made[name.rstrip("_")] += 1
        return get_branch(simulation, name, *arguments, **options)

    monkeypatch.setattr(Simulation, "get_branch", counted_get_branch)
    simulation = Simulation(situation=described_households())
    for entity, variables in OUTPUT_VARIABLES.items():
        for variable in variables:
            simulation.calculate(variable, YEAR, map_to=entity)

    over_limit = [
        f"{name}: {count} made, limit {RECALCULATION_LIMITS.get(name, 0)}"
        for name, count in sorted(made.items())
        if count > RECALCULATION_LIMITS.get(name, 0)
    ]
    assert not over_limit, (
        "A current-law run makes more branches than RECALCULATION_LIMITS "
        "allows (see the comment there): " + "; ".join(over_limit)
    )
    # A limit on something these households never need would check nothing.
    never_made = sorted(set(RECALCULATION_LIMITS) - set(made))
    assert not never_made, (
        "No household here makes these branches. Remove their limits if the "
        "model no longer makes them, or change a household so that it does: "
        + ", ".join(never_made)
    )
