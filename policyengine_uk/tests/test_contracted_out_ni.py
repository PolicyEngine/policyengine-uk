"""Salary-related contracting out, Pension Schemes Act 1993 s.41, 6 April 2015."""

import pytest

from policyengine_uk import Simulation


def simulation(pay, year=2015, age=40, contracted=True, director=False, profits=0):
    person = {
        "age": {year: age},
        "employment_income": {year: pay},
        "self_employment_income": {year: profits},
        "is_full_year_category_a_director": {year: director},
    }
    if contracted is not None:
        person["is_in_contracted_out_pension_scheme"] = {year: contracted}
    return Simulation(
        situation={
            "people": {"worker": person},
            "benunits": {"family": {"members": ["worker"]}},
            "households": {"home": {"members": ["worker"], "region": {year: "LONDON"}}},
        }
    )


def contributions(pay, year=2015, **kwargs):
    sim = simulation(pay, year, **kwargs)
    return tuple(
        float(sim.calculate(f"ni_class_1_{side}", year)[0])
        for side in ("employee", "employer")
    )


def test_employee_on_30000_in_2015():
    # Rebate base = 30,000 - 5,824. The employer threshold is 8,112.
    assert contributions(30_000) == pytest.approx((2_294.336, 2_198.56), abs=0.005)


def test_default():
    assert contributions(30_000, contracted=None) == pytest.approx(
        (2_632.80, 3_020.544), abs=0.005
    )


@pytest.mark.parametrize("limit", [5_824, 8_060, 8_112, 40_040, 42_380, 42_385])
@pytest.mark.parametrize("offset", [-1, 0, 1])
def test_limits(limit, offset):
    # The model uses 52 weekly limits (UEL £42,380). Also check the
    # statutory annual UEL (£42,385). Only the rebate changes here.
    pay = limit + offset
    band = min(max(pay - 5_824, 0), 34_216)
    primary = 0.12 * max(min(pay, 42_380) - 8_060, 0)
    additional = 0.02 * max(pay - 42_380, 0)
    secondary = 0.138 * max(pay - 8_112, 0)
    employee, employer = contributions(pay)
    assert employee == pytest.approx(
        max(primary - 0.014 * band, 0) + additional, abs=0.005
    )
    # Section 41(1C)-(1D) gives the employer the entire unused credit.
    assert employee + employer == pytest.approx(
        primary + additional + secondary - 0.048 * band, abs=0.005
    )


@pytest.mark.parametrize("year, contracted", [(2015, False), (2016, True)])
def test_ordinary_rates(year, contracted):
    assert contributions(30_000, year, contracted=contracted) == pytest.approx(
        (2_632.80, 3_020.544), abs=0.005
    )


def test_over_state_pension_age():
    assert contributions(30_000, age=70) == pytest.approx((0, 3_020.544), abs=0.005)


def test_director():
    assert contributions(30_000, director=True) == pytest.approx(
        (2_294.336, 2_198.56), abs=0.005
    )


def test_under_21_zero_secondary_rate():
    # SSCBA s.9A(6) preserves liability even at 0%.
    assert contributions(30_000, age=19) == pytest.approx(
        (2_294.336, -821.984), abs=0.005
    )


def test_class_4_maximum_uses_unreduced_primary():
    # SI 2001/1004 reg 100(4). At the upper profits limit, Step Four
    # includes one spare week of Class 2 (53 less 52 weeks).
    sim = simulation(30_000, profits=42_385)
    band = 42_385 - 8_060
    step_four = band * 0.09 + 2.80 - 2_632.80
    maximum = step_four + (band - step_four / 0.09) * 0.02
    assert float(sim.calculate("ni_class_4", 2015)[0]) == pytest.approx(
        maximum, abs=0.005
    )


@pytest.mark.parametrize("paid", [1_283.49, 2_632.80])
def test_entered_primary(paid):
    # Reduced election (5.85% of £21,940) or ordinary contribution.
    sim = simulation(30_000, age=59)
    sim.set_input("ni_class_1_employee_primary", 2015, [paid])
    assert sim.calculate("ni_class_1_employee", 2015)[0] == pytest.approx(
        paid, abs=0.005
    )


@pytest.mark.parametrize("elapsed, months", [(8, 2), (9, 3), (10, 4)])
def test_turning_sixteen(elapsed, months):
    sim = simulation(30_000, age=15)
    sim.set_input("months_since_last_birthday", 2015, [elapsed])
    credit = months * (30_000 - 5_824) / 12 * 0.034
    if months == 3:
        assert round(credit, 2) == 205.50
    assert sim.calculate("ni_class_1_employer", 2015)[0] == pytest.approx(
        -credit, abs=0.005
    )
    assert sim.calculate("ni_class_1_employee", 2015)[0] == pytest.approx(
        months * (219.40 - (30_000 - 5_824) / 12 * 0.014), abs=0.005
    )
