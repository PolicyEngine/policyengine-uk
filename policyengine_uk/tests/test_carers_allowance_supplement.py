"""Section 81 of the Social Security (Scotland) Act 2018."""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.system import system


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
        (2019, 2 * 226.20),
        (2020, 460.20 + 230.10),
        (2021, 231.40 + 462.80),
        (2022, 2 * 245.70),
        (2023, 2 * 270.50),
        (2024, 2 * 288.60),
        (2025, 2 * 293.50),
        (2026, 0),
    ],
)
def test_annual_award_at_published_rates(year, expected):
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
        (2023, {"carers_allowance": 0, "carer_support_payment": 100}, 270.50),
        (2024, {"carers_allowance": 1, "carer_support_payment": 1}, 577.20),
        (2025, {"state_pension": 5000}, 0),
        (2025, {"state_pension": 4000}, 587),
        (2026, {"carers_allowance": 1, "carer_support_payment": 0}, 609.30),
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
        assert difference[0] == pytest.approx(587, abs=0.01), variable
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


def test_half_years_and_first_projected_uprating():
    amount = system.parameters.gov.social_security_scotland.carers_allowance_supplement.amount
    assert amount("2020-04-01") == 460.20
    assert amount("2020-10-01") == 230.10
    assert amount("2021-04-01") == 231.40
    assert amount("2021-10-01") == 462.80
    # September 2026 CPI: £304.65 × 1.035 = £315.31275, nearest 5p.
    assert amount("2027-04-01") == pytest.approx(315.30)
    assert amount("2027-10-01") == pytest.approx(315.30)


@pytest.mark.parametrize(
    "allowance, support, weekly, expected",
    [
        (0, 100, 0, 2 * 304.65),
        (100, 100, 11.70 * 52, 0),
        (100, 0, 11.70 * 52, 0),
    ],
)
def test_2026_alternative_supplements(allowance, support, weekly, expected):
    sim = carer(
        2026,
        carers_allowance=allowance,
        carer_support_payment=support,
        scottish_carer_supplement=weekly,
    )
    assert sim.calculate("carers_allowance_supplement", 2026)[0] == pytest.approx(
        expected
    )


@pytest.mark.parametrize(
    "age, variable",
    [
        (40, "council_tax_reduction_working_age_unearned_income"),
        (70, "council_tax_reduction_applicable_income"),
    ],
)
def test_scottish_ctr_disregards_supplement(age, variable):
    # SSI 2012/319 reg 27(1)(j)(xxi) excludes the payment at pension age.
    paid = carer(2024, age=age, carers_allowance=3500, private_pension_income=15000)
    unpaid = carer(
        2024,
        age=age,
        carers_allowance=3500,
        private_pension_income=15000,
        carers_allowance_supplement=0,
    )
    assert paid.calculate(variable, 2024)[0] == unpaid.calculate(variable, 2024)[0] > 0
    # SSI 2021/249 Sch 4 para 24(c) disregards recent payments as capital.
    capital = "council_tax_reduction_assessable_capital"
    assert paid.calculate(capital, 2024)[0] == unpaid.calculate(capital, 2024)[0]
