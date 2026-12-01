from datetime import date, timedelta

import pytest

from policyengine_uk import Simulation


def test_war_widows_pension_overlaps_only_in_the_award_weeks_it_is_paid():
    year = 2026
    weekly_overlap = {
        str(date(2026, 10, 4) + timedelta(weeks=week)): 188.15 for week in range(26)
    }
    situation = {
        "people": {
            "carer": {
                "age": {year: 50},
                "care_hours": {year: 35},
                "war_widows_pension_reported": {year: 4_891.90},
                "carer_support_payment_award_week_overlap": weekly_overlap,
            }
        },
        "benunits": {"family": {"members": ["carer"]}},
        "households": {"home": {"members": ["carer"], "country": {year: "SCOTLAND"}}},
    }
    sim = Simulation(situation=situation)
    assert sim.calculate("carer_support_payment", year)[0] == pytest.approx(
        2_247.70, abs=0.01
    )
    assert sim.calculate("scottish_carer_supplement", year)[0] == pytest.approx(
        304.20, abs=0.01
    )


@pytest.mark.parametrize(
    "year, sunday, weekly_overlap, supplement",
    [
        (2025, "2026-03-08", 0, 33.87),
        (2025, "2026-03-15", 83.30, 22.58),
        (2026, "2026-04-05", 86.45, 596.70),
    ],
)
def test_supplement_uses_the_rate_and_payability_of_each_award_week(
    year, sunday, weekly_overlap, supplement
):
    sim = Simulation(
        situation={
            "people": {
                "carer": {
                    "age": {year: 50},
                    "care_hours": {year: 35},
                    "carer_support_payment_award_week_overlap": {
                        sunday: weekly_overlap
                    },
                },
                "annual": {"age": {year: 50}, "care_hours": {year: 35}},
            },
            "benunits": {name: {"members": [name]} for name in ("carer", "annual")},
            "households": {
                name: {"members": [name], "country": {year: "SCOTLAND"}}
                for name in ("carer", "annual")
            },
        }
    )
    annual_supplement = 608.40 if year == 2026 else 0
    assert list(sim.calculate("scottish_carer_supplement", year)) == pytest.approx(
        [supplement, annual_supplement], abs=0.01
    )
    assert list(sim.calculate("carer_support_payment_overlapping_benefits", year)) == (
        pytest.approx([weekly_overlap, 0], abs=0.01)
    )
