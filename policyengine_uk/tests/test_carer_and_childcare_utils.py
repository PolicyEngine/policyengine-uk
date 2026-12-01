from types import SimpleNamespace as Node

import numpy as np
from numpy.testing import assert_allclose, assert_array_equal
from policyengine_core.periods import period

from policyengine_uk import Simulation
from policyengine_uk.utils import carers_allowance_taper as taper
from policyengine_uk.utils.childcare import (
    childcare_term_value,
    targeted_childcare_terms,
    universal_childcare_terms,
)
from policyengine_uk.utils.couple_carer_award import (
    limit_carer_benefit_to_one_partner,
    unlimited_carer_benefit_entitlement,
)
from policyengine_uk.variables.gov.dwp.carers_allowance_pre_couple_limit import (
    carers_allowance_pre_couple_limit,
)


def test_carer_parts_keep_the_larger_annual_award_when_weekly_amounts_tie():
    # Synthetic pounds and equal half years isolate the allocation.
    year = period("2030")
    simulation = Simulation(
        situation={
            "people": {
                "head": {"age": {"2030": 40}, "is_benunit_head": {"2030": True}},
                "partner": {"age": {"2030": 41}, "is_benunit_head": {"2030": False}},
            },
            "benunits": {
                "couple": {
                    "members": ["head", "partner"],
                    "partners_care_for_same_severely_disabled_person": {"2030": True},
                }
            },
        }
    )
    people = simulation.persons
    parts = [(0.5, np.array([90, 0])), (0.5, np.array([90, 90]))]
    assert_allclose(taper.carers_allowance_annual_award(parts), [4680, 2340])
    assert taper.carers_allowance_annual_award([]) == 0
    candidate, kept = taper.carers_allowance_shares_of_year(people, year, parts)
    assert_array_equal(candidate, [1, 0.5])
    assert_array_equal(kept, [1, 0])
    assert_array_equal(
        limit_carer_benefit_to_one_partner(people, year, np.array([0, 12])),
        [0, 12],
    )
    assert_array_equal(
        limit_carer_benefit_to_one_partner(people, year, np.array([12, 12])),
        [12, 0],
    )


def test_weekly_carer_parts_respect_age_take_up_and_disability():
    year = period("2025")
    simulation = Simulation(
        situation={
            "people": {
                str(i): {
                    "age": {"2025": age},
                    "care_hours": {"2025": hours},
                    "would_claim_carers_allowance": {"2025": takes_up},
                    "cares_for_severely_disabled_person": {"2025": disabled},
                    "is_gainfully_employed_for_carers_allowance": {"2025": employed},
                    "carers_allowance_weekly_earnings_above_limit": {"2025": excess},
                }
                for i, (age, hours, takes_up, disabled, employed, excess) in enumerate(
                    [
                        (16, 35, True, True, False, 0),
                        (15, 35, True, True, False, 0),
                        (16, 34, True, True, False, 0),
                        (16, 35, False, True, False, 0),
                        (16, 35, True, False, False, 0),
                        (16, 35, True, True, True, 20),
                        (16, 35, True, True, True, 110),
                    ]
                )
            },
            "households": {
                "home": {
                    "members": [str(i) for i in range(7)],
                    "region": {"2025": "NORTH_WEST"},
                }
            },
        }
    )
    # The actual taper date is outside this fixture.
    schedule = Node(
        gov=Node(
            dwp=Node(
                carers_allowance=Node(
                    min_age=16,
                    min_hours=35,
                    rate=90,
                    earnings_taper=Node(
                        applies=0.25, countries=["ENGLAND", "WALES"], rate=1
                    ),
                )
            )
        )
    )
    simulation.tracer.record_calculation_start(
        "carers_allowance_weekly_by_part_of_year", year
    )
    try:
        parts = taper.carers_allowance_weekly_by_part_of_year(
            simulation.persons, year, lambda _: schedule
        )
    finally:
        simulation.tracer.record_calculation_end()
    assert [share for share, _ in parts] == [0.75, 0.25]
    assert_array_equal(parts[0][1], [90, 0, 0, 0, 0, 0, 0])
    assert_array_equal(parts[1][1], [90, 0, 0, 0, 0, 70, 0])


def test_supplied_carer_entitlement_and_award_have_priority():
    year = period("2025")
    simulation = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {"2025": 40},
                    "is_entitled_to_carer_benefit": {"2025": False},
                    "carers_allowance_pre_couple_limit": {"2025": 0},
                },
            },
        }
    )
    people = simulation.persons
    variable = carers_allowance_pre_couple_limit
    assert_array_equal(unlimited_carer_benefit_entitlement(people, year), [False])
    assert not taper.calculated_by_model(people, year, variable)
    assert_array_equal(
        taper.carries_parts_of_year(
            people, year, variable, np.array([0]), np.array([0])
        ),
        [False],
    )


def test_native_carer_award_carries_parts_only_when_the_amount_matches():
    year = period("2025")
    simulation = Simulation(situation={"people": {"adult": {"age": {"2025": 40}}}})
    people = simulation.persons
    variable = carers_allowance_pre_couple_limit
    assert taper.calculated_by_model(people, year, variable)
    assert_array_equal(
        taper.carries_parts_of_year(
            people, year, variable, np.array([10.004]), np.array([10])
        ),
        [True],
    )
    assert_array_equal(
        taper.carries_parts_of_year(
            people, year, variable, np.array([0]), np.array([0.004])
        ),
        [False],
    )


def test_childcare_terms_begin_after_the_birthday_and_stop_at_school():
    year = period("2026")
    values = {
        "date_of_birth": np.array([20230401, 20230901, 20240401]),
        "age": np.array([3, 3, 2]),
        "months_since_last_birthday": np.zeros(3),
        "early_years_term_share_before_school": np.array([1, 1, 2 / 3]),
        "max_free_entitlement_hours_used": np.array([15, 15, 15]),
        "universal_childcare_entitlement_eligible": np.ones(3, dtype=bool),
    }
    unit_values = {
        "extended_childcare_entitlement_eligible": np.zeros(3, dtype=bool),
        "targeted_childcare_entitlement_eligible": np.ones(3, dtype=bool),
        "would_claim_universal_childcare": np.ones(3, dtype=bool),
        "would_claim_targeted_childcare": np.ones(3, dtype=bool),
    }

    class People:
        count = 3

        def __call__(self, name, _):
            return values[name]

        def benunit(self, name, _):
            return unit_values[name]

    parameters = Node(
        gov=Node(
            dfe=Node(
                weeks_per_year=39,
                universal_childcare_entitlement=Node(age=Node(min=3), hours=585),
                targeted_childcare_entitlement=Node(
                    age_eligibility=Node(thresholds=[2, 3], amounts=[1, 0]),
                    hours_entitlement=585,
                ),
                childcare_funding_rate=Node(thresholds=[-np.inf, 3], amounts=[8, 5]),
            )
        )
    )
    people = People()

    def params_at(_):
        return parameters

    assert_array_equal(
        universal_childcare_terms(people, year, params_at),
        [[False, False, False], [True, False, False], [True, True, False]],
    )
    assert_array_equal(
        targeted_childcare_terms(people, year, params_at),
        [[True, True, False], [False, True, True], [False, False, False]],
    )
    # The 39-week fixture gives each term 13 weeks at 15 hours, or 195 hours.
    assert_allclose(
        childcare_term_value(people, year, params_at, "universal"), [1950, 975, 0]
    )
    assert_allclose(
        childcare_term_value(people, year, params_at, "targeted"), [1560, 3120, 1560]
    )


def test_unlimited_entitlement_infers_positive_awards_and_reported_receipt():
    year = period("2025")
    simulation = Simulation(
        situation={
            "people": {
                "positive": {
                    "age": {"2025": 40},
                    "carers_allowance_pre_overlap": {"2025": 20},
                },
                "reported": {
                    "age": {"2025": 40},
                    "receives_carer_support_payment": {"2025": True},
                },
                "nonpositive": {
                    "age": {"2025": 40},
                    "carers_allowance_pre_overlap": {"2025": -1},
                },
            },
        }
    )
    assert_array_equal(
        unlimited_carer_benefit_entitlement(simulation.persons, year),
        [True, True, False],
    )
