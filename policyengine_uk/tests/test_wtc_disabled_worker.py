"""SI 2002/2005 regulations 4 and 9, and Schedule 2 amounts.

Each element is paid by the day, rounded up to the penny (SI 2002/2008 reg 7(3)).
"""

import pytest

from policyengine_uk import Simulation

# 365 days of 2024-25 at £6.68, £10.79, £2.79, £4.68 and £6.85.
BASIC, DISABILITY, THIRTY_HOURS = 2_438.20, 3_938.35, 1_018.35
SEVERE, COUPLE = 1_708.20, 2_500.25


def claim(hours=16, year=2024, partner=None, **facts):
    adults = {
        "worker": {
            "age": 40,
            "hours_worked": hours * 52,
            "employment_income": 7_000,
            "working_tax_credit_reported": 1,
            **facts,
        }
    }
    if partner is not None:
        adults["partner"] = {"age": 40, **partner}
    people = {
        name: {key: {year: value} for key, value in inputs.items()}
        for name, inputs in adults.items()
    }
    family = {
        "members": list(people),
        "would_claim_uc": {year: False},
        "would_claim_uc_at_legacy_closure": {year: False},
    }
    return Simulation(
        situation={
            "people": people,
            "benunits": {"family": family},
            "households": {"home": {"members": list(people)}},
        }
    )


def award(sim, year=2024):
    return sim.calculate("working_tax_credit", year)[0]


def test_worker_on_pip_at_16_hours():
    # £7,000 is below £7,955. Standard daily living gives no severe element.
    sim = claim(pip_dl_category="STANDARD")
    assert award(sim) == pytest.approx(BASIC + DISABILITY, abs=0.01)


@pytest.mark.parametrize("facts", [{"pip_dl_category": "STANDARD"}, {}])
def test_existing_disability_proxy(facts):
    sim = claim(is_disabled_for_benefits=True, **facts)
    assert award(sim) == pytest.approx(BASIC + DISABILITY, abs=0.01)


@pytest.mark.parametrize(
    "facts, expected",
    [
        ({"hours": 15, "pip": 100}, 0),
        ({"hours": 30, "pip_m": 100}, BASIC + THIRTY_HOURS + DISABILITY),
        ({"dla_sc_category": "LOWER"}, BASIC + DISABILITY),
        ({"dla_m": 100}, BASIC + DISABILITY),
        ({"attendance_allowance": 100, "age": 70}, BASIC + DISABILITY),
        ({"armed_forces_independence_payment": 100}, BASIC + DISABILITY + SEVERE),
        ({"adult_disability_payment": 100}, BASIC + DISABILITY),
        ({"child_disability_payment": 100, "age": 17}, BASIC + DISABILITY),
        ({"pip": 100, "dla": 100}, BASIC + DISABILITY),
        ({"pip": 100, "meets_wtc_schedule_1": False}, 0),
        ({"is_disabled_for_benefits": True, "meets_wtc_schedule_1": False}, 0),
        ({"pip": 100, "is_disabled_for_benefits": False}, BASIC + DISABILITY),
        (
            {"hours": 30, "dla": 100, "meets_wtc_schedule_1": False},
            BASIC + THIRTY_HOURS,
        ),
        ({"meets_wtc_schedule_1": True}, 0),
        ({"pip": 0, "dla": -1, "incapacity_benefit": 100}, 0),
        ({"partner": {"pip": 100}}, 0),
        ({"partner": {}, "pip": 100}, BASIC + DISABILITY + COUPLE),
        (
            {"partner": {"hours_worked": 16 * 52, "dla": 100}, "pip": 100},
            BASIC + COUPLE + 2 * DISABILITY,
        ),
        ({"pip": 100, "working_tax_credit_reported": 0}, 0),
    ],
)
def test_worker_conditions(facts, expected):
    assert award(claim(**facts)) == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize(
    "year, facts, expected",
    [
        # 366 days at £5.36 and £8.12.
        (2015, {"pip": 100}, 1_961.76 + 2_971.92),
        (2021, {"child_disability_payment": 100, "age": 17}, 0),
        # 365 days at £5.68 and £9.17.
        (2022, {"child_disability_payment": 100, "age": 17}, 2_073.20 + 3_347.05),
        (2025, {"pip_dl_category": "STANDARD"}, 0),
    ],
)
def test_award_dates(year, facts, expected):
    sim = claim(year=year, employment_income=5_000, **facts)
    assert award(sim, year) == pytest.approx(expected, abs=0.01)
