"""SI 2002/2005 regulations 4 and 9, and Schedule 2 annual amounts."""

import pytest

from policyengine_uk import Simulation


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


def test_worker_on_pip_at_16_hours():
    # £7,000 is below £7,955. Standard daily living gives no severe element.
    sim = claim(pip_dl_category="STANDARD")
    assert sim.calculate("working_tax_credit", 2024)[0] == 2_435 + 3_935


@pytest.mark.parametrize("facts", [{"pip_dl_category": "STANDARD"}, {}])
def test_existing_disability_proxy(facts):
    sim = claim(is_disabled_for_benefits=True, **facts)
    assert sim.calculate("working_tax_credit", 2024)[0] == 6_370


@pytest.mark.parametrize(
    "facts, expected",
    [
        ({"hours": 15, "pip": 100}, 0),
        ({"hours": 30, "pip_m": 100}, 2_435 + 1_015 + 3_935),
        ({"dla_sc_category": "LOWER"}, 6_370),
        ({"dla_m": 100}, 6_370),
        ({"attendance_allowance": 100, "age": 70}, 6_370),
        ({"armed_forces_independence_payment": 100}, 6_370 + 1_705),
        ({"adult_disability_payment": 100}, 6_370),
        ({"child_disability_payment": 100, "age": 17}, 6_370),
        ({"pip": 100, "dla": 100}, 6_370),
        ({"pip": 100, "meets_wtc_schedule_1": False}, 0),
        ({"is_disabled_for_benefits": True, "meets_wtc_schedule_1": False}, 0),
        ({"pip": 100, "is_disabled_for_benefits": False}, 6_370),
        ({"hours": 30, "dla": 100, "meets_wtc_schedule_1": False}, 3_450),
        ({"meets_wtc_schedule_1": True}, 0),
        ({"pip": 0, "dla": -1, "incapacity_benefit": 100}, 0),
        ({"partner": {"pip": 100}}, 0),
        ({"partner": {}, "pip": 100}, 6_370 + 2_500),
        ({"partner": {"hours_worked": 16 * 52, "dla": 100}, "pip": 100}, 12_805),
        ({"pip": 100, "working_tax_credit_reported": 0}, 0),
    ],
)
def test_worker_conditions(facts, expected):
    assert claim(**facts).calculate("working_tax_credit", 2024)[0] == expected


@pytest.mark.parametrize(
    "year, facts, expected",
    [
        (2015, {"pip": 100}, 1_960 + 2_970),
        (2021, {"child_disability_payment": 100, "age": 17}, 0),
        (2022, {"child_disability_payment": 100, "age": 17}, 2_070 + 3_345),
        (2025, {"pip_dl_category": "STANDARD"}, 0),
    ],
)
def test_award_dates(year, facts, expected):
    sim = claim(year=year, employment_income=5_000, **facts)
    assert sim.calculate("working_tax_credit", year)[0] == expected
