"""Synthetic households for SR 2016/250, Part 3."""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.model_api import add
from policyengine_uk.variables.gov.gov_spending import GOV_SPENDING_VARIABLES
from policyengine_uk.variables.household.income.household_benefits import (
    HOUSEHOLD_BENEFIT_VARIABLES,
)
from policyengine_uk.variables.household.income.hbai_household_net_income import (
    HBAI_HOUSEHOLD_NET_INCOME_ADDS,
    HBAI_HOUSEHOLD_NET_INCOME_SUBTRACTS,
)

PAYMENT = "ni_pip_supplementary_payment"


def home(year=2025, dla=139.75, pip=82.30, weeks=52, region="NORTHERN_IRELAND"):
    person = {"age": {year: 40}, "pip": {year: pip * 52}}
    if dla is not None:
        person["pre_transfer_dla_weekly"] = {year: dla}
    if weeks is not None:
        person["ni_pip_supplementary_payment_weeks"] = {year: weeks}
    return Simulation(
        situation={
            "people": {"p": person},
            "benunits": {"b": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "region": {year: region}}},
        }
    )


def test_drop_from_dla_to_pip():
    # £57.45 x 75% = £43.0875, truncated under reg 10(2) before multiplying.
    assert home().calculate(PAYMENT, 2025)[0] == pytest.approx(2240.16, abs=0.001)


@pytest.mark.parametrize(
    "dla, expected",
    [(92.29, 0), (92.30, 7.50), (92.31, 7.50), (92.32, 7.51)],
)
def test_weekly_threshold_and_truncation(dla, expected):
    assert home(dla=dla, weeks=1).calculate(PAYMENT, 2025)[0] == pytest.approx(expected)


@pytest.mark.parametrize(
    "inputs",
    [
        {"pip": 0},
        {"dla": None},
        {"weeks": None},
        {"weeks": -1},
        {"region": "LONDON"},
        {"region": "WALES"},
        {"region": "SCOTLAND"},
    ],
)
def test_no_payment(inputs):
    assert home(**inputs).calculate(PAYMENT, 2025)[0] == 0


@pytest.mark.parametrize(
    "year, weeks",
    [
        (2015, 0),
        (2016, 38),
        (2017, 53),
        (2018, 53),
        (2019, 52),
        (2020, 0),
        (2021, 10),
        (2022, 53),
        (2023, 53),
        (2024, 53),
        (2025, 53),
        (2026, 53),
        (2027, 52),
        (2028, 0),
    ],
)
def test_tax_year_limits(year, weeks):
    # At most one award date per seven days, including partial boundary weeks.
    sim = home(year=year, dla=100, pip=80, weeks=54)
    assert sim.calculate(PAYMENT, year)[0] == 15 * weeks


def test_income_and_disregards():
    paid, unpaid = home(), home(weeks=0)
    for name in (
        "household_benefits",
        "gov_spending",
        "household_net_income",
        "hbai_benefits",
        "hbai_household_net_income",
    ):
        change = paid.calculate(name, 2025)[0] - unpaid.calculate(name, 2025)[0]
        assert change == pytest.approx(2240.16, abs=0.01), name
    for name in (
        "pip",
        "income_tax",
        "taxable_social_security_income",
        "universal_credit",
        "housing_benefit",
        "income_support",
        "pension_credit",
        "esa_income",
        "jsa_income",
        "working_tax_credit",
        "child_tax_credit",
        "council_tax_benefit",
    ):
        np.testing.assert_array_equal(
            paid.calculate(name, 2025), unpaid.calculate(name, 2025)
        )


def test_omitted_inputs_preserve_original_sums_bit_for_bit():
    rng = np.random.default_rng(3378)
    people, units, homes = {}, {}, {}
    for i, region in enumerate(["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"] * 5):
        key = str(i)
        people[key] = {
            "age": {2025: int(rng.integers(20, 80))},
            "employment_income": {2025: float(rng.uniform(0, 60000))},
            "pip": {2025: float(rng.uniform(0, 7000))},
        }
        units[key] = {"members": [key]}
        homes[key] = {"members": [key], "region": {2025: region}}
    sim = Simulation(
        situation={"people": people, "benunits": units, "households": homes}
    )
    assert not sim.calculate(PAYMENT, 2025).any()
    household = sim.populations["household"]
    period = sim.get_holder(PAYMENT).get_known_periods()[0]
    for name, terms in (
        ("household_benefits", HOUSEHOLD_BENEFIT_VARIABLES),
        ("gov_spending", GOV_SPENDING_VARIABLES),
        ("hbai_benefits", sim.tax_benefit_system.variables["hbai_benefits"].adds),
        (
            "hbai_household_net_income_before_reset_to_zero",
            HBAI_HOUSEHOLD_NET_INCOME_ADDS,
        ),
    ):
        original = add(household, period, [term for term in terms if term != PAYMENT])
        if name == "hbai_household_net_income_before_reset_to_zero":
            original -= add(household, period, HBAI_HOUSEHOLD_NET_INCOME_SUBTRACTS)
        assert (
            sim.calculate(name, 2025).tobytes() == original.astype(np.float32).tobytes()
        ), name


@pytest.mark.parametrize(
    "year, dla, award, current, expected",
    [
        (2025, 148.40, 137.25, 139.60, 8.36),
        (2026, 150.95, 139.60, 144.90, 8.51),
        (2024, 139.10, 128.65, 137.25, 7.83),
        (2023, 156.90, 126.35, 139.10, 22.91),
    ],
)
def test_reassessment_before_april(year, dla, award, current, expected):
    sim = home(year=year, dla=dla, pip=current, weeks=1)
    sim.set_input("pip_at_reassessment_weekly", year, [award])
    assert sim.calculate(PAYMENT, year)[0] == pytest.approx(expected)
    assert sim.calculate("pip", year)[0] == pytest.approx(current * 52)


def test_half_year_pip_receipts():
    sim = home(weeks=26)
    sim.set_input("pip", 2025, [2139.80])
    sim.set_input("pip_at_reassessment_weekly", 2025, [82.30])
    assert sim.calculate(PAYMENT, 2025)[0] == pytest.approx(1120.08, abs=0.001)
    assert sim.calculate("pip", 2025)[0] == pytest.approx(2139.80)


def test_zero_reassessment_award_excludes_part_three():
    sim = home()
    sim.set_input("pip_at_reassessment_weekly", 2025, [0])
    assert sim.calculate(PAYMENT, 2025)[0] == 0


@pytest.mark.parametrize("previous, remaining", [(26, 27), (53, 0), (10, 30)])
def test_one_year_limit_across_april(previous, remaining):
    # At most 53 weekly award dates, including a partial boundary week.
    sim = home(weeks=30)
    sim.set_input("region", 2024, ["NORTHERN_IRELAND"])
    sim.set_input("pre_transfer_dla_weekly", 2024, [139.75])
    sim.set_input("pip", 2024, [82.30 * 52])
    sim.set_input("ni_pip_supplementary_payment_weeks", 2024, [previous])
    assert sim.calculate(PAYMENT, 2025)[0] == pytest.approx(remaining * 43.08)
    assert sim.calculate(PAYMENT, 2024)[0] == pytest.approx(previous * 43.08)
