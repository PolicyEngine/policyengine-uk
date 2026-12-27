"""A payroll report beside a trade in the four London working-age schemes.

Paragraph 52(3)(a) takes the reported tax off the pay. Paragraph 62 charges the
profit a notional tax and Class 4. Half of workplace pension contributions come
off the pay. Half of personal ones come off the profit left first, and off the pay
only where that profit cannot cover them.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

COUNCILS = np.array(["MERTON", "NEWHAM", "KINGSTON_UPON_THAMES", "WESTMINSTER"])
TAX = "council_tax_reduction_tax_deduction"
INCOME = "council_tax_reduction_applicable_income"
HOMES = 400


def workers(year, councils, **inputs):
    count = len(councils)
    values = {
        "age": np.full(count, 45),
        "weekly_hours": np.full(count, 25),
        **inputs,
    }
    names = [f"worker_{i}" for i in range(count)]
    return Simulation(
        situation={
            "people": {
                name: {key: {year: value[i].item()} for key, value in values.items()}
                for i, name in enumerate(names)
            },
            "benunits": {
                f"family_{i}": {"members": [name], "would_claim_uc": {year: False}}
                for i, name in enumerate(names)
            },
            "households": {
                f"home_{i}": {
                    "members": [name],
                    "region": {year: "LONDON"},
                    "local_authority": {year: str(councils[i])},
                }
                for i, name in enumerate(names)
            },
        }
    )


@pytest.mark.parametrize("year", [2025, 2026])
def test_pension_contributions_and_a_report_leave_other_income_alone(year):
    rng = np.random.default_rng(year)
    councils = COUNCILS[np.arange(HOMES) % 4]
    # Pay alone bears no Class 1. Three councils use the report alongside
    # notional deductions on the trade. Westminster estimates tax on pay.
    pay = np.round(rng.uniform(100, 6_000, HOMES), 2)
    pension = np.round(rng.uniform(0, 6_000, HOMES), 2)
    profit = np.round(rng.uniform(0, 60_000, HOMES), 2) * (rng.random(HOMES) < 0.8)
    blind = np.round(rng.uniform(2_000, 3_200, HOMES)) * (rng.random(HOMES) < 0.3)
    report = np.round(rng.uniform(0, 1, HOMES) * pay, 2)

    # Paragraph 62: 20% above the allowances, which include the blind person's
    # allowance except in Westminster, and 6% Class 4 from £12,570 to £50,270.
    allowances = 12_570 + blind * (councils != "WESTMINSTER")
    notional = 0.2 * np.maximum(0, profit - allowances) + 0.06 * np.maximum(
        0, np.minimum(profit, 50_270) - 12_570
    )
    profit_left = profit - notional
    # A third pay up to all their pay into a workplace scheme.
    workplace = np.round(rng.uniform(0, 1, HOMES) * pay, 2) * (np.arange(HOMES) % 3 < 1)
    # Half the personal contributions reach up to all the earnings left, and a
    # fifth of them end within £500 of the profit left.
    most = pay - workplace / 2 + profit_left
    half = rng.uniform(0, 1, HOMES) * most
    near = np.arange(HOMES) % 5 == 0
    edge = profit_left + rng.uniform(-500, 500, HOMES)
    half = np.where(near, np.clip(edge, 0, most), half)
    contributions = np.floor(half * 200) / 100
    half = contributions / 2

    sim = workers(
        year,
        councils,
        employment_income=pay,
        private_pension_income=pension,
        self_employment_income=profit,
        blind_persons_allowance=blind,
        personal_pension_contributions=contributions,
        employee_pension_contributions=workplace,
        employment_income_tax_paid=report,
    )
    pay_left = pay - workplace / 2 - np.maximum(0, half - profit_left)
    taken = np.minimum(report, pay_left)
    assert (taken < report).any() and (half > profit_left).any()

    # Westminster retains the estimate until Schedule 7 is modelled.
    # Price pay as the extra tax over pension and trade income. For both
    # years the English rates here are 20% and 40% above the basic band.
    def tax(wages):
        earnings = wages + np.where(profit > 1_000, profit, 0)
        paid = workplace + contributions
        # FA 2004 ss 188–191. Only relief at source can exceed earnings.
        relief = np.minimum(
            paid, earnings + np.minimum(contributions, np.maximum(0, 3_600 - earnings))
        )
        taxable = np.maximum(0, earnings + pension - 12_570 - blind - relief)
        ordinary = 0.20 * taxable + 0.20 * np.maximum(0, taxable - 37_700)

        # FA 2004 ss 192 and 227. Add back relief at source for the
        # annual allowance charge and extend the band for higher-rate payers.
        excess = np.maximum(0, paid - 60_000)
        ras = np.minimum(contributions, relief)
        reduced = np.maximum(0, earnings + pension - 12_570 - blind - relief + ras)
        limit = 37_700 + np.where(reduced > 37_700, ras, 0)
        higher = np.clip(reduced + excess - limit, 0, excess)
        return ordinary + 0.20 * (excess + higher)

    estimate = np.maximum(0, tax(pay) - tax(0))
    taken = np.where(councils == "WESTMINSTER", estimate, taken)
    np.testing.assert_allclose(
        sim.calculate(TAX, year), taken + notional, atol=0.01, rtol=0
    )
    # Net earnings are never below nil, and £5 a week of them is disregarded
    # except in Westminster. All the pension still counts.
    earnings = pay + profit_left - taken - half - workplace / 2
    assert (earnings >= -0.01).all()
    disregard = np.minimum(np.maximum(earnings, 0), 260) * (councils != "WESTMINSTER")
    income = np.asarray(sim.calculate(INCOME, year))
    np.testing.assert_allclose(
        income, pension + earnings - disregard, atol=0.01, rtol=0
    )
    assert (income >= pension - 0.01).all()


@pytest.mark.parametrize("council, award", [("MERTON", 2146.76), ("NEWHAM", 1502.73)])
@pytest.mark.parametrize("child", [False, True])
def test_support_component_couple_keeps_main_award(council, award, child):
    # Main disregards the worker's net pay and ESA is below the couple rate.
    people = {
        "claimant": {"age": {2026: 40}},
        "partner": {
            "age": {2026: 40},
            "employment_income": {2026: 10600},
            "employment_income_tax_paid": {2026: 0},
            "weekly_hours": {2026: 12},
            "esa_contrib_reported": {2026: 7586.80},
            "esa_includes_support_component": {2026: True},
        },
    }
    if child:
        people["child"] = {"age": {2026: 7}}
    sim = Simulation(
        situation={
            "people": people,
            "benunits": {
                "family": {
                    "members": list(people),
                    "is_married": {2026: False},
                    "would_claim_uc": {2026: False},
                    "would_claim_council_tax_reduction": {2026: True},
                }
            },
            "households": {
                "home": {
                    "members": list(people),
                    "region": {2026: "LONDON"},
                    "local_authority": {2026: council},
                    "council_tax": {2026: 2146.76},
                }
            },
        }
    )
    assert sim.calculate("council_tax_reduction", 2026)[0] == pytest.approx(
        award, abs=0.01
    )


def test_westminster_always_estimates_and_other_councils_check_own_family_esa_or_credits():
    # Westminster keeps the £0 estimate until Schedule 7 is modelled.
    # Elsewhere only the worker’s own family can block the £500 report.
    people = {
        "worker": {
            "age": {2026: 40},
            "employment_income": {2026: 8000},
            "employment_income_tax_paid": {2026: 500},
        },
        "adult": {"age": {2026: 38}},
    }
    for status, value, separate, expected in [
        ("esa_contrib", 0, False, 500),
        ("esa_contrib", 1, False, 0),
        ("receives_limited_capability_for_work_credits", True, False, 0),
        ("esa_contrib", 1, True, 500),
    ]:
        for council in COUNCILS:
            families = [["worker"], ["adult"]] if separate else [list(people)]
            sim = Simulation(
                situation={
                    "people": {
                        **people,
                        "adult": {**people["adult"], status: {2026: value}},
                    },
                    "benunits": {
                        str(i): {"members": members, "would_claim_uc": {2026: False}}
                        for i, members in enumerate(families)
                    },
                    "households": {
                        "home": {
                            "members": list(people),
                            "region": {2026: "LONDON"},
                            "local_authority": {2026: str(council)},
                        }
                    },
                }
            )
            assert sim.calculate(TAX, 2026)[0] == pytest.approx(
                0 if council == "WESTMINSTER" else expected, abs=0.01
            )
