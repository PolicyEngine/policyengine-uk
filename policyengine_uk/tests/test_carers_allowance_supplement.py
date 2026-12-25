"""Section 81 of the Social Security (Scotland) Act 2018."""

import pytest

from policyengine_uk import Simulation


def carer(year, country="SCOTLAND", **inputs):
    person = {"age": 40, "care_hours": 40, **inputs}
    return Simulation(
        situation={
            "people": {"p": {key: {year: value} for key, value in person.items()}},
            "benunits": {"b": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "country": {year: country}}},
        }
    )


def test_carer_in_scotland_2018():
    sim = carer(2018)
    assert sim.calculate("carers_allowance", 2018)[0] == pytest.approx(64.60 * 52)
    assert sim.calculate("carers_allowance_supplement", 2018)[0] == pytest.approx(
        2 * (73.10 - 64.60) * 26
    )


@pytest.mark.parametrize(
    "year, expected",
    [
        (2017, 0),
        (2019, 52 * (73.10 - 66.15)),
        (2020, 52 * (74.35 - 67.25) + 230.10),
        (2021, 52 * (74.70 - 67.60) + 231.40),
        (2022, 52 * (77 - 69.70)),
        (2023, 52 * (84.80 - 76.75)),
        (2024, 52 * (90.50 - 81.90)),
        (2025, 52 * (92.05 - 83.30)),
        (2026, 0),
    ],
)
def test_annual_award_at_actual_jsa_floor(year, expected):
    sim = carer(year)
    assert sim.calculate("carers_allowance_supplement", year)[0] == pytest.approx(
        expected
    )


@pytest.mark.parametrize(
    "year, inputs, expected",
    [
        (2022, {"country": "ENGLAND"}, 0),
        (2022, {"state_pension": 5000}, 0),
        (2022, {"carers_allowance": 0, "carer_support_payment": 100}, 0),
        (2023, {"carers_allowance": 0, "carer_support_payment": 100}, 209.30),
        (2024, {"carers_allowance": 1, "carer_support_payment": 1}, 447.20),
        (2025, {"state_pension": 5000}, 0),
        (2025, {"state_pension": 4000}, 455),
        (2026, {"carers_allowance": 1, "carer_support_payment": 0}, 473.20),
    ],
)
def test_receipt_on_qualifying_dates(year, inputs, expected):
    sim = carer(year, **inputs)
    assert sim.calculate("carers_allowance_supplement", year)[0] == pytest.approx(
        expected
    )


def test_supplement_reaches_household_once():
    paid = carer(2025)
    unpaid = carer(2025, carers_allowance_supplement=0)
    for variable in (
        "household_benefits",
        "household_net_income",
        "hbai_benefits",
        "hbai_household_net_income",
        "gov_spending",
    ):
        difference = paid.calculate(variable, 2025) - unpaid.calculate(variable, 2025)
        assert difference[0] == pytest.approx(455, abs=0.01), variable
    # UC Regulations 2013 reg. 66 and SI 2018/872 arts. 2-7.
    for variable in (
        "universal_credit",
        "income_support",
        "jsa_income",
        "esa_income",
        "pension_credit",
        "housing_benefit",
    ):
        assert paid.calculate(variable, 2025)[0] == unpaid.calculate(variable, 2025)[0]
