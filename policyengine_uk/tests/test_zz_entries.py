"""Throwaway: every tax result entered, right, wrong and zero."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent))
from zz_own_sums import build, draw, flat, law, nations, score

PAY = "low_earners_pension_payment"
RESULTS = """total_income_charged_to_tax total_income personal_allowance allowances
received_allowances_earned_income received_allowances_savings_income received_allowances_dividend_income
trade_loss_relief_against_savings_and_dividends non_savings_income_after_allowances
taxable_property_income_after_allowances earned_taxable_income non_savings_taxable_income savings_allowance
basic_rate_savings_income_pre_starter savings_starter_rate_income basic_rate_savings_income
higher_rate_savings_income add_rate_savings_income earned_income_tax property_income_tax savings_income_tax
dividend_income_tax income_tax_pre_charges capped_mcad property_finance_costs_relieved property_finance_cost_relief
pension_tax_allowance meets_marriage_allowance_income_conditions marriage_allowance
marriage_allowance_tax_reduction_limit marriage_allowance_tax_reduction personal_pension_contributions_tax
income_tax""".split()
YEARS = [2024, 2025, 2026, 2027, 2029]


@pytest.mark.parametrize("part", range(4))
@pytest.mark.parametrize("kind", ["right", "wrong", "zero"])
@pytest.mark.parametrize("half", [False, True])
def test_entries(half, kind, part):
    total = further = 0
    lines = []
    sets = [[n] for n in RESULTS[part::4]]
    if part == 0:
        sets.append(RESULTS)
    if part == 1:
        sets.append(["personal_allowance", "allowances", "received_allowances_earned_income"])
    for k, names in enumerate(sets):
        year = YEARS[(k + part) % len(YEARS)]
        g = np.random.default_rng([k, part, half, 9])
        homes = draw(year, 260, seed=500 + 10 * k + part)
        nat = nations(homes)
        plain = build(year, homes)
        want, f = law(plain, year, nat)
        before = np.array(plain.calculate(PAY, year), dtype=float)
        keep = g.random(len(nat)) < 0.5 if half else np.ones(len(nat), bool)
        entries = {}
        for name in names:
            v = np.array(plain.calculate(name, year), dtype=float)
            if kind == "wrong":
                v = np.round(v * g.uniform(0.3, 1.9, len(v)) + g.choice([0, 500], len(v)), 2)
                if name.startswith("meets"):
                    v = 1 - np.minimum(1, np.round(v))
            if kind == "zero":
                v = v * 0
            entries[name] = [
                (bool(x) if name.startswith("meets") else float(x)) if y else None for x, y in zip(v, keep)
            ]
        sim = build(year, homes, entries)
        got = np.array(sim.calculate(PAY, year), dtype=float)
        far, over = score(got, want)
        total += len(got)
        further += far.sum()
        label = names[0] if len(names) == 1 else f"{len(names)} together"
        if far.any() or (kind == "right" and not half and abs(got - before).max() > 0.02):
            lines.append(f"  {label} {year}: FURTHER {far.sum()} paid before {(before > 0).sum()} now {(got > 0).sum()}")
            for i in np.flatnonzero(far)[:2]:
                hh = np.repeat(np.arange(len(homes)), [len(m) for _, m in homes])
                m = np.flatnonzero(hh == hh[i])
                lines.append(f"    {nat[i]} got {got[m]} law {want[m]} entry {[entries[names[0]][z] for z in m]} {[flat(homes)[z] for z in m]}"[:380])
    pytest.fail("\n".join([f"EN {kind} {'half' if half else 'all'} part {part}: people {total} FURTHER {further}"] + lines), pytrace=False)
