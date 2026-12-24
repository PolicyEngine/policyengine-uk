"""Throwaway look at households."""

import random

import numpy as np
import pytest

from policyengine_uk import Simulation

LOAN = "support_for_mortgage_interest_loan"
ELIGIBLE = "support_for_mortgage_interest_eligible"
S = "support_for_mortgage_interest_"


def run(year, families, reform=None, region="SOUTH_EAST", trace=False):
    """Each family is (person inputs, family inputs), all in one simulation."""
    people, benunits, households = {}, {}, {}
    for i, (person, family) in enumerate(families):
        people[f"p{i}"] = {k: {year: v} for k, v in person.items()}
        benunits[f"b{i}"] = {
            "members": [f"p{i}"],
            **{k: {year: v} for k, v in family.items()},
        }
        households[f"h{i}"] = {
            "members": [f"p{i}"],
            "region": {year: region},
            "tenure_type": {year: "OWNED_WITH_MORTGAGE"},
        }
    simulation = Simulation(
        situation={"people": people, "benunits": benunits, "households": households},
        reform=reform,
    )
    simulation.trace = trace
    return simulation


def uc(debt, insurance=0, months=12):
    return (
        {"age": 40},
        {
            "would_claim_uc": True,
            S + "loan_capital": debt,
            S + "insurance_payments": insurance,
            S + "months_on_benefit": months,
        },
    )


def esa(debt, insurance=0, months=12):
    return (
        {"age": 50},
        {
            "claimant_or_partner_esa_income": 4_000,
            "would_claim_uc": False,
            S + "loan_capital": debt,
            S + "insurance_payments": insurance,
            S + "months_on_benefit": months,
        },
    )


def show(rows):
    raise AssertionError("\n" + "\n".join(str(row) for row in rows))


def _figures():
    rows = []
    for year, name, family in [
        (2025, "F1 week 70.38", esa(100_000, 70.38)),
        (2025, "F1 month 305", esa(100_000, 305)),
        (2025, "F1 UC month 305", uc(100_000, 305)),
        (2026, "F2", uc(170_062.43, 6_224.28)),
        (2026, "F2 none", uc(170_062.43)),
        (2026, "170010 less 12 x 518.53", uc(170_010, 6_222.36)),
        (2026, "body household", uc(120_000, 0, 0)),
        (2026, "minus insurance", uc(100_000, -500)),
        (2026, "minus debt", uc(-100_000, 0)),
        (2026, "minus months", uc(100_000, 0, -5)),
        (2026, "endless insurance", uc(100_000, float("inf"))),
        (2026, "endless debt", uc(float("inf"))),
        (2026, "a penny of debt", uc(0.01)),
        (2026, "14p of debt", uc(0.14)),
        (2026, "13p of debt", uc(0.13)),
        (2026, "200000.01", uc(200_000.01)),
        (2026, "199999.99", uc(199_999.99)),
        (2024, "one month's cover at the later rate", uc(100_000, 305)),
        (2018, "2018 wait 8.99", uc(100_000, 0, 8.99)),
        (2030, "2030", uc(100_000)),
        (2017, "2017", uc(100_000, 10)),
    ]:
        s = run(year, [family, uc(0), esa(50_000)])
        rows.append(
            (year, name, s.calculate(LOAN, year).tolist(), s.calculate(ELIGIBLE, year).tolist())
        )
    for name, reform in [
        ("rate 5%", {"standard_interest_rate": 0.05}),
        ("rate 0", {"standard_interest_rate": 0}),
        ("limit 300000", {"capital_limit.higher": 300_000}),
        ("wait 0", {"qualifying_period.universal_credit": 0}),
    ]:
        reform = {
            f"gov.dwp.support_for_mortgage_interest.{k}": {"2026-01-01.2030-12-31": v}
            for k, v in reform.items()
        }
        s = run(2026, [uc(250_000, 0, 0), uc(250_000)], reform)
        rows.append((name, s.calculate(LOAN, 2026).tolist()))
    s = run(2026, [uc(170_062.43, 6_224.28), uc(1_000)], trace=True)
    rows.append(("traced", s.calculate(LOAN, 2026).tolist()))
    show(rows)


@pytest.mark.parametrize("year", [2018, 2021, 2023, 2024, 2026, 2030])
def test_the_loan_entered_as_insurance_leaves_none(year):
    rng = random.Random(year + 5)
    make = [uc, esa]
    drawn = [
        (make[i % 2], round(rng.uniform(1, 260_000), 2), round(rng.uniform(0, 12), rng.choice([0, 2, 5])))
        for i in range(600)
    ]
    before = run(year, [f(d, 0, m) for f, d, m in drawn]).calculate(LOAN, year)
    after = run(
        year, [f(d, float(x), m) for (f, d, m), x in zip(drawn, before)]
    )
    assert (before > 0).sum() > 200
    assert (np.asarray(after.calculate(LOAN, year)) == 0).all()
    assert not np.asarray(after.calculate(ELIGIBLE, year)).any()


@pytest.mark.parametrize("year", [2023, 2025, 2026])
def test_taxed_pension_equal_to_the_guarantee(year):
    rng = random.Random(year)
    families, expected = [], []
    for _ in range(1500):
        pence = rng.randrange(260_000, 400_000) * 5
        guarantee = 2_514_00 + pence * 4 // 5
        families.append(
            (
                {"age": 72, "private_pension_income": pence / 100},
                {"minimum_guarantee": guarantee / 100, S + "loan_capital": 100_000},
            )
        )
    s = run(year, families)
    loan = np.asarray(s.calculate(LOAN, year), dtype=float)
    award = np.asarray(s.calculate("pension_credit", year), dtype=float)
    gap = np.asarray(s.calculate("pension_credit_income", year), dtype=float) - np.asarray(
        s.calculate("minimum_guarantee", year), dtype=float
    )
    lost = np.where(loan < loan.max() - 1)[0]
    print(year, int(((gap < 0) & (abs(gap) < 0.01)).sum()), "a step below")
    assert len(lost) == 0, (
        [
            ("near", int((abs(gap) < 0.01).sum()), "max", loan.max(), "no award", int((award == 0).sum())),
            ("below by a step", int(((gap < 0) & (abs(gap) < 0.01)).sum()), "lost", len(lost)),
        ]
        + [(families[i], award[i], gap[i], loan[i]) for i in lost[:4]]
    )


def test_a_stored_step_below_with_no_award():
    s = run(
        2026,
        [
            (
                {"age": 72},
                {
                    "minimum_guarantee": 12_376,
                    "pension_credit_income": x,
                    "pension_credit": 0,
                    S + "loan_capital": 100_000,
                },
            )
            for x in (12_375.99, 12_375.999, 12_376, 12_376.001, 12_377)
        ],
    )
    show([s.calculate(LOAN, 2026).tolist()])
