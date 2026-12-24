"""The nil, flat and reduced rates and shared care, beyond the YAML cases.

Expected values come from Child Support Act 1991 Schedule 1 and SI 2012/2677
regulations 43 and 44, worked by hand.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data.economic_assumptions import YEAR_SPECIFIC_INPUTS
from policyengine_uk.system import system

YEAR = "2026"
PREFIX = "child_maintenance_service_"
FLAT_RATE = "gov.dwp.child_maintenance_service.flat_rate.amount"


def _simulation(facts, reform=None):
    person = {"age": {YEAR: 35}, "employment_income": {YEAR: 8_112}}
    person |= {f"{PREFIX}{name}": {YEAR: value} for name, value in facts.items()}
    return Simulation(
        situation={
            "people": {"person": person},
            "benunits": {"benunit": {"members": ["person"]}},
            "households": {
                "household": {
                    "members": ["person"],
                    "country": {YEAR: "ENGLAND"},
                    "region": {YEAR: "LONDON"},
                    "tenure_type": {YEAR: "OWNED_OUTRIGHT"},
                    "council_tax": {YEAR: 0},
                }
            },
        },
        reform=reform,
    )


def _income_route(income):
    return {
        "assessed_route": "INCOME",
        "assessed_gross_weekly_income": income,
        "qualifying_children": 2,
        "relevant_other_children": 0,
        "shared_care_nights": 104,
    }


@pytest.mark.parametrize(
    "date, amount, percentages",
    [
        # Regulation 43 as made, when the flat rate was £5.
        (
            "2013-11-24",
            5,
            [
                [0.19, 0.164, 0.156, 0.152, 0.152],
                [0.27, 0.235, 0.225, 0.219, 0.219],
                [0.33, 0.288, 0.277, 0.269, 0.269],
            ],
        ),
        # The table SI 2013/1654 put in its place, when the flat rate became £7.
        (
            "2013-11-25",
            7,
            [
                [0.17, 0.141, 0.132, 0.124, 0.124],
                [0.25, 0.212, 0.199, 0.189, 0.189],
                [0.31, 0.264, 0.249, 0.238, 0.238],
            ],
        ),
    ],
)
def test_amounts_and_percentages_changed_together(date, amount, percentages):
    p = system.parameters(date).gov.dwp.child_maintenance_service
    assert p.flat_rate.amount == amount
    assert p.nil_rate.gross_weekly_income_limit == amount
    assert p.shared_care.minimum_weekly_amount == amount
    other_children = np.arange(5)
    scales = (
        p.reduced_rate.one_qualifying_child,
        p.reduced_rate.two_qualifying_children,
        p.reduced_rate.three_or_more_qualifying_children,
    )
    for scale, expected in zip(scales, percentages, strict=True):
        np.testing.assert_allclose(scale.calc(other_children), expected, atol=1e-8)


def test_the_rates_do_not_change_income_or_budgets():
    baseline = _simulation({})
    assessed = _simulation(_income_route(156))

    # 7 + 56 x 25% = 21; 104 nights take off two-sevenths: 15.
    assert assessed.calculate(f"{PREFIX}weekly_rate", YEAR)[0] == pytest.approx(21)
    after = f"{PREFIX}weekly_rate_after_shared_care"
    assert assessed.calculate(after, YEAR)[0] == pytest.approx(15)
    for variable in ("household_net_income", "household_benefits", "gov_spending"):
        np.testing.assert_array_equal(
            assessed.calculate(variable, YEAR),
            baseline.calculate(variable, YEAR),
            err_msg=variable,
        )


@pytest.mark.parametrize(
    "income, before, after",
    [
        # Paragraph 8 leaves a flat rate set by income alone, whatever its size.
        (80, 10, 10),
        # The flat rate is also the fixed part of the reduced rate:
        # 10 + 56 x 25% = 24; 24 x 5/7 = 17.142857.
        (156, 24, 17.142857),
        # The basic rate has no fixed part: 600 x 16% = 96; 96 x 5/7 = 68.571429.
        (600, 96, 68.571429),
    ],
)
def test_a_flat_rate_reform_reaches_the_flat_and_reduced_rates(income, before, after):
    simulation = _simulation(_income_route(income), reform={FLAT_RATE: {YEAR: 10}})
    rate = simulation.calculate(f"{PREFIX}weekly_rate", YEAR)[0]
    shared = simulation.calculate(f"{PREFIX}weekly_rate_after_shared_care", YEAR)[0]
    assert rate == pytest.approx(before, abs=1e-4)
    assert shared == pytest.approx(after, abs=1e-4)


def test_the_route_and_the_nights_belong_to_one_year():
    assert {
        f"{PREFIX}assessed_route",
        f"{PREFIX}shared_care_nights",
    } <= YEAR_SPECIFIC_INPUTS
