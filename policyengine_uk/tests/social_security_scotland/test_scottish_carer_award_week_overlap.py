from datetime import date, timedelta

import pytest

from policyengine_uk import Simulation


def test_war_widows_pension_reduces_only_the_weeks_it_overlaps():
    # Regulation 16(2) floors each award week at zero. Regulation 14A
    # pays the supplement for each week with positive Carer Support Payment.
    # https://www.legislation.gov.uk/ssi/2023/302/2026-04-05
    sundays = [
        (date(2026, 4, 12) + timedelta(weeks=week)).isoformat() for week in range(52)
    ]
    sim = Simulation(
        situation={
            "people": {
                "carer": {
                    "age": {"2026": 38},
                    "care_hours": {"2026": 35},
                    "cares_for_severely_disabled_person": {"2026": True},
                    "war_widows_pension_reported": {"2026": 4891.90},
                    "carer_support_payment_pre_overlap_weekly": dict.fromkeys(
                        sundays, 86.45
                    ),
                    "carer_support_payment_overlapping_benefits_weekly": dict(
                        zip(sundays, [0] * 26 + [188.15] * 26)
                    ),
                }
            },
            "households": {
                "home": {"members": ["carer"], "country": {"2026": "SCOTLAND"}}
            },
        }
    )

    assert sim.calculate("carer_support_payment_pre_overlap", 2026)[0] == pytest.approx(
        4495.40, abs=0.01
    )
    assert sim.calculate("carer_support_payment_overlapping_benefits", 2026)[
        0
    ] == pytest.approx(4891.90, abs=0.01)
    assert {
        "carer_support_payment": sim.calculate("carer_support_payment", 2026)[0],
        "scottish_carer_supplement": sim.calculate("scottish_carer_supplement", 2026)[
            0
        ],
    } == pytest.approx(
        {"carer_support_payment": 2247.70, "scottish_carer_supplement": 304.20},
        abs=0.01,
    )


def test_award_week_inputs_apply_only_to_the_person_and_fiscal_year_supplied():
    sim = Simulation(
        situation={
            "people": {
                "weekly": {
                    "carer_support_payment_pre_overlap_weekly": {
                        "2026-04-12": 86.45,
                        "2027-04-11": 83.30,
                    },
                    "carer_support_payment_overlapping_benefits_weekly": {
                        "2026-04-12": 45.07,
                        "2027-04-11": 43.42,
                    },
                },
                "annual": {
                    "age": {"2026": 38},
                    "care_hours": {"2026": 35},
                    "cares_for_severely_disabled_person": {"2026": True},
                    "war_widows_pension_reported": {"2026": 2343.64},
                    "carer_support_payment_pre_overlap_weekly": {"2026-04-12": 86.45},
                },
            },
            "households": {
                "weekly_home": {
                    "members": ["weekly"],
                    "country": {"2026": "SCOTLAND"},
                },
                "annual_home": {
                    "members": ["annual"],
                    "country": {"2026": "SCOTLAND"},
                },
            },
        }
    )
    assert sim.calculate("carer_support_payment", 2026).tolist() == pytest.approx(
        [41.38, 2151.76], abs=0.01
    )
    assert sim.calculate("scottish_carer_supplement", 2026).tolist() == pytest.approx(
        [11.70, 608.40], abs=0.01
    )
    assert sim.calculate("carer_support_payment", 2027)[0] == pytest.approx(
        39.88, abs=0.01
    )

    sim.set_input(
        "carer_support_payment_overlapping_benefits_weekly", "2026-04-12", [45.07, 0]
    )
    assert sim.calculate("carer_support_payment", 2026).tolist() == pytest.approx(
        [41.38, 86.45], abs=0.01
    )
    assert sim.calculate("scottish_carer_supplement", 2026).tolist() == pytest.approx(
        [11.70, 11.70], abs=0.01
    )
