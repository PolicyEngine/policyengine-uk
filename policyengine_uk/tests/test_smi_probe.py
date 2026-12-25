"""Throwaway look at households."""

from fractions import Fraction as F

import numpy as np
import pytest

from policyengine_uk import Simulation

LOAN = "support_for_mortgage_interest_loan"
ELIGIBLE = "support_for_mortgage_interest_eligible"
S = "support_for_mortgage_interest_"
REGIONS = ["SOUTH_EAST", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]


def run(year, families, reform=None):
    """Each family is (people, family inputs, region), all in one simulation."""
    people, benunits, households = {}, {}, {}
    for i, (members, family, region) in enumerate(families):
        names = [f"p{i}_{j}" for j in range(len(members))]
        for name, person in zip(names, members):
            people[name] = {k: {year: v} for k, v in person.items()}
        benunits[f"b{i}"] = {
            "members": names,
            **{k: {year: v} for k, v in family.items()},
        }
        households[f"h{i}"] = {
            "members": names,
            "region": {year: region},
            "tenure_type": {year: "OWNED_WITH_MORTGAGE"},
        }
    s = Simulation(
        situation={"people": people, "benunits": benunits, "households": households},
        reform=reform,
    )
    return (
        np.asarray(s.calculate(LOAN, year), dtype=float),
        np.asarray(s.calculate(ELIGIBLE, year), dtype=bool),
    )


def smi(debt, insurance=0, months=12, **others):
    return {
        S + "loan_capital": debt,
        S + "insurance_payments": insurance,
        S + "months_on_benefit": months,
        **others,
    }


def uc(debt, insurance=0, months=12, region="SOUTH_EAST", age=40):
    return [{"age": age}], smi(debt, insurance, months, would_claim_uc=True), region


def old(benefit, debt, insurance=0, months=12, region="SOUTH_EAST"):
    return (
        [{"age": 50}],
        smi(debt, insurance, months, would_claim_uc=False, **{benefit: 4_000}),
        region,
    )


def pc(debt, insurance=0, pension=5_000, region="SOUTH_EAST", **others):
    return (
        [{"age": 75, "private_pension_income": pension}],
        smi(debt, insurance, 0, **others),
        region,
    )


ESA = "claimant_or_partner_esa_income"
JSA = "claimant_or_partner_jsa_income"
CASES = [
    (2025, "week of ESA", old(ESA, 100_000, 70.38), 3_589.62),
    (2025, "month typed for ESA", old(ESA, 100_000, 305), 3_355),
    (2025, "month of UC", uc(100_000, 305), 3_355),
    (2025, "week of JSA", old(JSA, 100_000, 70.38), 3_589.62),
    (2025, "week of IS", old("income_support", 100_000, 70.38), 3_589.62),
    (2025, "52 rounded weeks", old(ESA, 100_000, 3_659.76), 0.24),
    (2025, "minus insurance", old(ESA, 100_000, -70.38), 3_660),
    *[(2026, f"F2 {r}", uc(170_062.43, 6_224.28, region=r), 0) for r in REGIONS],
    *[(2026, f"F2 uninsured {r}", uc(170_062.43, region=r), 6_224.28) for r in REGIONS],
    *[(2026, f"PC {r}", pc(100_000.01, 2_000, region=r), 3_660) for r in REGIONS],
    *[(2026, f"PC 99,999.99 {r}", pc(99_999.99, region=r), 3_660) for r in REGIONS],
    (2026, "ESA in NI", old(ESA, 100_000, region="NORTHERN_IRELAND"), 1_784.88),
    (2026, "ESA in Scotland", old(ESA, 100_000, region="SCOTLAND"), 862.36),
    (2026, "ESA in Scotland, insured", old(ESA, 100_000, 862.36, region="SCOTLAND"), 0),
    (2026, "would not claim PC", pc(100_000, pension=12_376, would_claim_pc=False), 0),
    (2026, "PC excess of a penny", pc(100_000, pension=12_376.01), 3_659.99),
    (2026, "body", uc(120_000, 0, 0), 3_294),
    (2026, "no debt", uc(0), 0),
    (2026, "limit", uc(200_000), 7_320),
    (2026, "13p", uc(0.13), 0),
    (2026, "14p", uc(0.14), 0.01),
    (2030, "2030", uc(100_000, 3_659.99), 0.01),
    (2022, "2022 pay of 1", ([{"age": 40}, {"age": 40, "employment_income": 1}], smi(1e5, would_claim_uc=True), "WALES"), 0),
    (2022, "2022 no pay", ([{"age": 40}, {"age": 40}], smi(1e5, would_claim_uc=True), "WALES"), 2_090),
    (2023, "2023 pay of 1", ([{"age": 40}, {"age": 40, "employment_income": 1}], smi(1e5, would_claim_uc=True), "WALES"), 2_761.01),
]


@pytest.mark.parametrize("year", sorted({c[0] for c in CASES}))
def test_figures_alone_and_among_neighbours(year):
    cases = [c for c in CASES if c[0] == year]
    loans, eligible = run(year, [c[2] for c in cases])
    wrong = []
    for (_, name, family, expected), loan, ok in zip(cases, loans, eligible):
        if abs(loan - expected) > 0.0006 or ok != (expected > 0):
            wrong.append((name, expected, loan, bool(ok)))
        alone, alone_ok = run(year, [family])
        if alone[0] != loan or alone_ok[0] != ok:
            wrong.append((name, "alone", alone[0], loan))
    print(year, [(c[1], round(x, 4)) for c, x in zip(cases, loans)])
    assert not wrong, wrong


def test_a_reform_part_way_through_the_year():
    reform = {
        "gov.dwp.support_for_mortgage_interest.standard_interest_rate": {
            "2026-10-06.2030-12-31": 0.05
        }
    }
    full = float(F(183, 365) * 3660 + F(182, 365) * 5000)
    waited = float((F(183, 365) - F(1, 4)) * 3660 + F(182, 365) * 5000)
    loans, eligible = run(
        2026,
        [uc(1e5), uc(1e5, 0, 0), uc(1e5, round(full, 2)), uc(1e5, round(full - 0.01, 2)), pc(1e5, pension=12_376)],
        reform,
    )
    assert loans == pytest.approx(
        [round(full, 2), round(waited, 2), 0, 0.01, round(full, 2)], abs=0.0006
    )
    assert eligible.tolist() == [True, True, False, True, True]
