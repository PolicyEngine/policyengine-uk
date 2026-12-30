import numpy as np
import pytest

from policyengine_uk.tests.test_low_earners_pension_payment import simulate

PAYMENT = "relief_at_source_shortfall"


def saver(wages, gross=3_600, **other):
    return dict(employment_income=wages, personal_pension_contributions=gross, **other)


def test_basic_rate_floor():
    # FA 2004 s. 192: £720 less tax saved on £0, £0, £1,430 at 20%,
    # £3,600 at 8.75%, and £3,600 at 20%, respectively.
    people = [
        saver(0),
        saver(8_000),
        saver(14_000),
        saver(12_570, dividend_income=20_000),
        saver(30_000),
        # Savings within the starting rate and personal savings allowance.
        saver(12_570, savings_interest_income=5_000),
        # Restoring £1,800 of tapered allowance saves more than basic rate.
        saver(110_000),
        # £7,000 less £5,000 starting band and £1,000 savings allowance
        # leaves £1,000 taxed at 20% without the contribution.
        saver(12_570, savings_interest_income=7_000),
    ]
    sim = simulate(2025, people, households=[[f"person_{i}"] for i in range(8)])
    np.testing.assert_allclose(
        sim.calculate(PAYMENT, 2025),
        [720.0000, 720.0000, 434.0000, 405.0000, 0.0000, 720.0000, 0.0000, 520.0000],
        atol=0.001,
        rtol=0,
    )


def test_scottish_starter_band():
    # £2,827 at 19% and £773 at 20% leaves 1% of £2,827 missing.
    sim = simulate(2025, [saver(16_170)], "SCOTLAND")
    assert sim.calculate(PAYMENT, 2025)[0] == pytest.approx(28.2700, abs=0.001)


@pytest.mark.parametrize("reverse", [False, True])
def test_marriage_allowance(reverse):
    # The £252 reduction covers the recipient's £246 even without the £600.
    couple = [saver(9_000), saver(13_800, 600)]
    expected = [720.0000, 120.0000]
    if reverse:
        couple.reverse()
        expected.reverse()
    groups = [["person_0", "person_1"], ["person_2"]]
    sim = simulate(2025, couple + [saver(14_000)], benunits=groups, households=groups)
    np.testing.assert_allclose(
        sim.calculate(PAYMENT, 2025), expected + [434.0000], atol=0.001, rtol=0
    )


def test_relief_limits_and_defaults():
    # FA 2004 ss. 188-191. Net pay uses £1,000 of £5,000 earnings first.
    people = [saver(0, gross, age=74) for gross in (3599.99, 3600, 3600.01)]
    people += [
        saver(5_000, gross, employee_pension_contributions=1_000)
        for gross in (3999.99, 4000, 4000.01)
    ]
    people += [
        saver(0, age=75),
        saver(0, age=76),
        saver(0, 0, employee_pension_contributions=0, employer_pension_contributions=0),
        saver(8_000, 0, employee_pension_contributions=600),
        saver(8_000, 0, employer_pension_contributions=600),
        saver(8_000, 0, pension_contributions_via_salary_sacrifice=600),
    ]
    np.testing.assert_allclose(
        simulate(2025, people).calculate(PAYMENT, 2025),
        [719.9980, 720.0000, 720.0000, 799.9980, 800.0000, 800.0000] + [0.0000] * 6,
        atol=0.001,
        rtol=0,
    )


def test_budget_and_means_tests():
    people = [saver(8_000), saver(0, age=70)]
    groups = [["person_0"], ["person_1"]]
    actual = simulate(2025, people, households=groups)
    control = simulate(
        2025, [dict(p, **{PAYMENT: 0}) for p in people], households=groups
    )
    for sim in (actual, control):
        sim.set_input("rent", 2025, np.array([6_000, 6_000]))
        sim.set_input("tenure_type", 2025, np.array(["RENT_FROM_COUNCIL"] * 2))
    for name in ("universal_credit", "pension_credit", "housing_benefit"):
        award = control.calculate(name, 2025)
        assert award.max() > 0, name
        np.testing.assert_array_equal(actual.calculate(name, 2025), award)
    for name in ("income_tax", "gov_tax", "national_insurance"):
        np.testing.assert_array_equal(
            actual.calculate(name, 2025), control.calculate(name, 2025)
        )
    for name in (
        "household_net_income",
        "household_benefits",
        "gov_spending",
        "gov_balance",
    ):
        change = actual.calculate(name, 2025) - control.calculate(name, 2025)
        np.testing.assert_allclose(
            change, -720.0000 if name == "gov_balance" else 720.0000, atol=0.01, rtol=0
        )


@pytest.mark.parametrize("year", [2015, 2016, 2017, 2018, 2019, 2030])
def test_scottish_basic_rate_across_years(year):
    # The 20% basic rate applies even before the starter band existed.
    sim = simulate(year, [saver(0)], "SCOTLAND")
    assert sim.calculate(PAYMENT, year)[0] == pytest.approx(720.0000, abs=0.001)
