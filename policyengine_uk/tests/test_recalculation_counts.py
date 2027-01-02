"""A current-law run recalculates no more often than its recorded limits.

Some formulas compare what a household would pay under other inputs: whether
a couple gains from a Marriage Allowance election, whether a landlord gains
from the property allowance, what a claimant's tax would be without earnings,
what a low earner's pension contributions save them.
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
# Branches are made inside branches. The property allowance choice is weighed
# three times: for the simulation, and in the two means-test calculations that
# keep property income (a pensioner's Council Tax Reduction leaves it out).
# The Marriage Allowance election is weighed ten times: for the simulation, in
# each of the three means-test calculations, and on both routes of each
# property allowance choice. Tax with other inputs is worked out eleven times:
# three times for the means tests, four times without a Scottish carer's
# supplement (once for each formula that needs the tax it adds), three times
# for the low earner's pension payment, and once without personal pension
# contributions, for the relief they get. The branches holding only some
# households (``household_subset``) count twice, because the simulation's
# current-law copy gets one too.
#
# If this test fails, first look for a way to calculate less: share one
# calculation between the formulas that need it, or keep the new one out of
# the branches that would repeat it. Raise a limit only when a rule needs the
# extra calculation, and say why in the pull request. Lower it when a change
# makes fewer, or a later rise back to it would pass.
RECALCULATION_LIMITS = {
    # Weighing a couple's Marriage Allowance election: the couples'
    # households, then their tax in the three cases compared, all worked out
    # in one branch.
    "electing_households": 20,
    "marriage_allowance_cases": 10,
    # Weighing a landlord's property allowance against their loan interest:
    # the landlords' households, then their tax on each route.
    "property_allowance_households": 6,
    "property_allowance_used": 3,
    "property_allowance_not_used": 3,
    # Tax with other inputs, such as everyone's earnings set to nil.
    "means_test_adjusted_inputs": 13,
    # The tax on the income that Council Tax Reduction counts beside pay: the
    # pensioners' households, with the reliefs they really get, then the other
    # households.
    "council_tax_reduction_other_tax": 2,
    "council_tax_reduction_ordinary_tax": 2,
    # Its limit where a pensioner has pay beside income left out: their homes.
    "council_tax_reduction_pay": 2,
    # The tax that a Scottish carer's supplement adds: the carers' households.
    "supplement_tax": 8,
    # Whether pension contributions saved a low earner less tax than relief at
    # source would have: the contributors' households.
    "low_earners_pension_payment": 2,
    # Whether personal pension contributions saved less tax than the relief at
    # source they got: the contributors' households. The low earner's payment
    # leaves out workplace contributions instead, so neither gives the other.
    "personal_pension_relief_shortfall": 2,
    # Whether a donor's tax covers their Gift Aid, with their personal pension
    # contributions left in income: the donors' households, then their tax.
    "gift_aid_donors": 2,
    "without_relief_at_source": 1,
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

# Each household's families and its own inputs. Between them they need every
# comparison in RECALCULATION_LIMITS.
HOUSEHOLDS = {
    # Rent from a lodger above the Rent a Room limit is taxed, so the Council
    # Tax Reduction formula also works out the tax on it without earnings.
    "worker_with_lodger": {
        "families": [
            {
                "married": False,
                "members": {
                    "worker": {
                        "age": 30,
                        "employment_income": 28_000,
                        "rent_from_boarders_and_lodgers": 9_000,
                    }
                },
            }
        ],
        "inputs": {},
    },
    "unemployed_renter": {
        "families": [{"married": False, "members": {"adult": {"age": 45}}}],
        "inputs": SOCIAL_RENT,
    },
    "single_trader": {
        "families": [
            {
                "married": False,
                "members": {"trader": {"age": 50, "self_employment_income": 15_000}},
            }
        ],
        "inputs": {"council_tax": 1_500},
    },
    "lone_parent_renter": {
        "families": [
            {
                "married": False,
                "members": {
                    "parent": {"age": 35, "employment_income": 12_000},
                    "child": {"age": 6},
                },
            }
        ],
        "inputs": SOCIAL_RENT,
    },
    "one_earner_family": {
        "families": [
            {
                "married": True,
                "members": {
                    "earner": {"age": 38, "employment_income": 40_000},
                    "spouse": {"age": 36},
                    "older_child": {"age": 8},
                    "younger_child": {"age": 4},
                },
            }
        ],
        "inputs": {},
    },
    # The lower earner gives up part of their allowance.
    "couple_transferring_allowance": {
        "families": [
            {
                "married": True,
                "members": {
                    "higher_earner": {"age": 40, "employment_income": 30_000},
                    "lower_earner": {"age": 40, "employment_income": 5_000},
                },
            }
        ],
        "inputs": {},
    },
    # Profits within the property allowance, with loan interest to relieve
    # instead: the landlord's choice is weighed on tax.
    "landlord_couple": {
        "families": [
            {
                "married": True,
                "members": {
                    "landlord": {
                        "age": 50,
                        "employment_income": 30_000,
                        "property_income": 900,
                        "property_finance_costs": 2_000,
                    },
                    "spouse": {"age": 50, "employment_income": 6_000},
                },
            }
        ],
        "inputs": {},
    },
    # Wages and a trade, so tax is worked out without wages, and without either.
    "working_pensioner_couple": {
        "families": [
            {
                "married": True,
                "members": {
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
            }
        ],
        "inputs": {"council_tax": 1_500, **SOCIAL_RENT},
    },
    # Savings interest, which a pensioner's Council Tax Reduction leaves out.
    "working_pensioner_with_savings": {
        "families": [
            {
                "married": False,
                "members": {
                    "pensioner": {
                        "age": 75,
                        "employment_income": 2_000,
                        "private_pension_income": 6_000,
                        "savings_interest_income": 2_000,
                        "state_pension_reported": 9_000,
                    }
                },
            }
        ],
        "inputs": {"council_tax": 1_200, **SOCIAL_RENT},
    },
    # The adult child is a family of their own, a non-dependant for the
    # parent's Universal Credit.
    "renter_with_adult_child": {
        "families": [
            {
                "married": False,
                "members": {"parent": {"age": 55, "employment_income": 9_000}},
            },
            {
                "married": False,
                "members": {"adult_child": {"age": 24, "employment_income": 11_000}},
            },
        ],
        "inputs": {"council_tax": 1_500, **SOCIAL_RENT},
    },
    # Wages below the Personal Allowance, so pension contributions taken from
    # pay before tax save nothing: the low earner's pension payment compares
    # tax with and without them.
    "low_earner_with_workplace_pension": {
        "families": [
            {
                "married": False,
                "members": {
                    "worker": {
                        "age": 30,
                        "employment_income": 12_000,
                        "employee_pension_contributions": 600,
                    }
                },
            }
        ],
        "inputs": {},
    },
    # Scotland pays carers a supplement that is taxed but that the older means
    # tests don't count, so the tax it adds is worked out.
    "scottish_carer": {
        "families": [
            {"married": False, "members": {"carer": {"age": 45, "care_hours": 40}}}
        ],
        "inputs": {"country": "SCOTLAND", **SOCIAL_RENT},
    },
    # Tax too low to cover the gift, and a personal pension contribution, which
    # the Gift Aid charge puts back into income to work out that tax.
    "donor_with_personal_pension": {
        "families": [
            {
                "married": False,
                "members": {
                    "donor": {
                        "age": 60,
                        "employment_income": 14_000,
                        "personal_pension_contributions": 1_000,
                        "gift_aid": 2_000,
                    }
                },
            }
        ],
        "inputs": {},
    },
}


def described_households():
    """HOUSEHOLDS as one situation, each input given for YEAR.

    Everyone gets every input that any person here has, as in a dataset, with
    nil where none is given. The model can work a formula out again for people
    whose inputs were left out, which a run on a dataset never needs.
    """

    def for_year(inputs):
        return {variable: {YEAR: value} for variable, value in inputs.items()}

    nil_inputs = {
        variable: 0
        for household in HOUSEHOLDS.values()
        for family in household["families"]
        for inputs in family["members"].values()
        for variable in inputs
    }
    situation = {"people": {}, "benunits": {}, "households": {}}
    for household_name, household in HOUSEHOLDS.items():
        everyone = []
        for number, family in enumerate(household["families"]):
            names = [f"{household_name}_{role}" for role in family["members"]]
            for name, inputs in zip(names, family["members"].values()):
                situation["people"][name] = for_year({**nil_inputs, **inputs})
            situation["benunits"][f"{household_name}_family_{number}"] = {
                "members": names,
                **for_year({"is_married": family["married"]}),
            }
            everyone += names
        situation["households"][household_name] = {
            "members": everyone,
            **for_year(household["inputs"]),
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
    # A limit on something these households never need would check nothing.
    never_made = sorted(set(RECALCULATION_LIMITS) - set(made))
    # Both are reported together: a renamed branch is one of each.
    problems = []
    if over_limit:
        problems.append(
            "A current-law run makes more branches than RECALCULATION_LIMITS "
            "allows. Look for a calculation it repeats before changing a limit "
            "(see the comment there): " + "; ".join(over_limit) + "."
        )
    if never_made:
        problems.append(
            "No household here makes these branches. Remove their limits if the "
            "model no longer makes them, or change a household so that it does: "
            + ", ".join(never_made)
            + "."
        )
    assert not problems, " ".join(problems)
