"""Synthetic households only. FA 2004 ss. 188, 190–192."""

import numpy as np
import pytest

from policyengine_uk import Simulation


SHORTFALL = "personal_pension_relief_shortfall"


@pytest.fixture(scope="module")
def template():
    return Simulation(situation={"people": {"template": {"age": {2025: 40}}}})


def simulate(template, homes, year=2025):
    people, families, households = {}, {}, {}
    for i, (region, adults) in enumerate(homes):
        members = []
        for facts in adults:
            name = str(len(people))
            members.append(name)
            values = {"age": 40, "employee_pension_contributions": 0, **facts}
            people[name] = {key: {year: value} for key, value in values.items()}
        families[str(i)] = {"members": members}
        households[str(i)] = {"members": members, "region": {year: region}}
    sim = template.clone(clone_tax_benefit_system=False)
    sim.build_from_situation(
        dict(people=people, benunits=families, households=households)
    )
    return sim


def test_missing_basic_rate_relief(template):
    homes = []
    for wages, dividends in [
        (0, 0),
        (8000, 0),
        (14000, 0),
        (12570, 20000),
        (30000, 0),
        (16170, 0),
    ]:
        region = "SCOTLAND" if wages == 16170 else "LONDON"
        for gross in (0, 3600):
            adult = dict(
                employment_income=wages,
                dividend_income=dividends,
                personal_pension_contributions=gross,
            )
            homes.append((region, [adult]))
    sim = simulate(template, homes)

    def change(name):
        values = sim.calculate(name, 2025).astype(float)
        return values[1::2] - values[::2]

    # Compare the household cash cost separately from any benefit change.
    # £3,600 × 80% = £2,880. Scotland saves £2,827 × 19% + £773 × 20%.
    cost = change("household_benefits") - change("household_net_income")
    correction = change(SHORTFALL)
    np.testing.assert_allclose(cost - correction, 2880, atol=0.001, rtol=0)
    np.testing.assert_allclose(
        correction, [720, 720, 434, 405, 0, 28.27], atol=0.001, rtol=0
    )


def test_limits(template):
    homes, expected = [], []

    def case(wages, gross, amount, region="LONDON", **facts):
        adult = dict(
            employment_income=wages, personal_pension_contributions=gross, **facts
        )
        homes.append((region, [adult]))
        expected.append(amount)

    for penny in (-0.01, 0, 0.01):
        for limit in (3600, 8000):
            wages = 0 if limit == 3600 else limit
            case(wages, limit + penny, min(limit, limit + penny) * 0.2)
        case(12570 + penny, 3600, 720 - max(0, penny) * 0.2)
        case(12570 + 2827 + penny, 3600, 720 - 2827 * 0.19, "SCOTLAND")
        case(16170 + penny, 3600, 28.27, "SCOTLAND")
        for boundary in (50270, 53870):
            case(boundary + penny, 3600, 0)
    case(0, 3600, 720, age=74)
    case(0, 3600, 0, age=75)
    case(0, 3600, 0, age=76)
    case(8000, 8000, 1400, employee_pension_contributions=1000)
    case(14000, 3600, 720 - 430 * 0.2, employee_pension_contributions=1000)
    case(0, 0, 0)
    homes.append(("LONDON", [{}]))
    expected.append(0)
    sim = simulate(template, homes)
    # The relief is paid in whole pence, so a fifth of a penny rounds off.
    np.testing.assert_allclose(
        sim.calculate(SHORTFALL, 2025), np.round(expected, 2), atol=0.001, rtol=0
    )


@pytest.mark.parametrize("reverse", [False, True])
def test_two_contributors(template, reverse):
    adults = [
        dict(employment_income=wages, personal_pension_contributions=3600)
        for wages in (0, 30000)
    ]
    if reverse:
        adults.reverse()
    sim = simulate(template, [("LONDON", adults), ("WALES", [adults[0]])])
    expected = [0, 720] if reverse else [720, 0]
    np.testing.assert_allclose(
        sim.calculate(SHORTFALL, 2025), expected + expected[:1], atol=0.001, rtol=0
    )


@pytest.mark.parametrize("year", [2012, 2013, 2014, 2015, 2030])
def test_model_years(template, year):
    homes = [("LONDON", [dict(personal_pension_contributions=3600)])]
    sim = simulate(template, homes, year)
    # UK income tax scales in this model start in 2015.
    np.testing.assert_allclose(
        sim.calculate(SHORTFALL, year), 720 if year >= 2015 else 0, atol=0.001
    )


def test_annual_allowance_charge_is_separate(template):
    homes = []
    for excess in (0, 38000):
        adult = dict(
            employment_income=14000,
            personal_pension_contributions=3600,
            pension_annual_allowance_chargeable_amount=excess,
        )
        homes.append(("LONDON", [adult]))
    sim = simulate(template, homes)
    assert sim.calculate("personal_pension_contributions_tax", 2025)[1] > 0
    # The charge crosses the higher-rate boundary. Ordinary tax saves £286
    # in both cases, irrespective of where the charge falls.
    np.testing.assert_allclose(
        sim.calculate(SHORTFALL, 2025), [434, 434], atol=0.001, rtol=0
    )


def test_household_relief_and_government_balance(template):
    homes = []
    for wages, dividends, age in [
        (0, 0, 40),
        (8000, 0, 40),
        (14000, 0, 40),
        (12570, 20000, 40),
        (30000, 0, 40),
        (16170, 0, 40),
        (0, 0, 70),
    ]:
        region = "SCOTLAND" if wages == 16170 else "LONDON"
        facts = dict(
            age=age,
            employment_income=wages,
            dividend_income=dividends,
            personal_pension_contributions=3600,
        )
        homes.append((region, [facts]))
    homes.extend(
        [
            (
                "LONDON",
                [dict(employment_income=8000, employee_pension_contributions=3600)],
            ),
            (
                "WALES",
                [
                    dict(
                        employment_income=8000,
                        pension_contributions_via_salary_sacrifice=3600,
                    )
                ],
            ),
            ("LONDON", [dict(personal_pension_contributions=0)]),
        ]
    )
    sim = simulate(template, homes)
    # Hold contributions and tax deductions fixed while isolating the top-up.
    without = simulate(
        template, [(region, [{**adult, SHORTFALL: 0}]) for region, (adult,) in homes]
    )

    def change(name):
        return sim.calculate(name, 2025).astype(float) - without.calculate(name, 2025)

    # £720 less ordinary tax saved, including £315 on dividends and
    # £2,827 × 19% + £773 × 20% in Scotland.
    expected = np.array([720, 720, 434, 405, 0, 28.27, 720, 0, 0, 0])
    np.testing.assert_allclose(
        change("household_net_income"), expected, atol=0.001, rtol=0
    )
    np.testing.assert_allclose(change("gov_balance"), -expected, atol=0.001, rtol=0)
    for name in (
        "universal_credit",
        "housing_benefit",
        "pension_credit",
        "council_tax_reduction",
        "income_tax",
    ):
        np.testing.assert_array_equal(change(name), 0)


def test_scottish_relief_before_starter_band(template):
    # S5M-03912(a): in 2017-18 the first band was basic (20%).
    # No tax saved on nil pay, full £720 already saved on £30,000.
    homes = [
        ("SCOTLAND", [dict(employment_income=pay, personal_pension_contributions=3600)])
        for pay in (0, 30000)
    ]
    sim = simulate(template, homes, 2017)
    np.testing.assert_allclose(
        sim.calculate(SHORTFALL, 2017), [720, 0], atol=0.001, rtol=0
    )
