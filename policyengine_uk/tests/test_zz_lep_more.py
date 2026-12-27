import numpy as np
import pytest

from policyengine_uk.tests.zz_lep_draw import KEYS, PAY, build, draw, from_model, gather
from policyengine_uk.tests.zz_lep_law import params, payment

STEP2 = ("covenanted_payments", "charitable_investment_gifts", "other_deductions")


def show(f, i, got, law, tag="O"):
    return f"{tag}{i} {f['nation'][i]} got {got[i]:.2f} law {law[i]:.2f} " + " ".join(f"{k}={f[k][i]:g}" for k in KEYS if f[k][i] and k != "partner_ani") + f" pt={f['partner_ani'][i]:.0f}"


def verdict(tag, got, law, f, count=3):
    tol = 0.06
    over = got > law + tol
    further = np.abs(got - law) > law + tol
    out = [f"@{tag} payers {(f['C'] > 0).sum()} due {(law > tol).sum()} nearer {(np.abs(got - law) < law - tol).sum()} FURTHER {further.sum()} over {over.sum()} max {(got - law).max():.2f} under {(got < law - tol).sum()} max {(law - got).max():.2f}"]
    for i in np.argsort(-(got - law))[:count]:
        if over[i]:
            out.append(show(f, i, got, law))
    return out


@pytest.mark.parametrize("year", [2024, 2025, 2026, 2027, 2028, 2030])
@pytest.mark.parametrize("kind", ["elections", "deductions"])
def test_more_facts(year, kind):
    homes = draw(year, 900, 500)
    g = np.random.default_rng([year, 8])
    for _, fams in homes:
        for fam in fams:
            adults = [p for p in fam if p["age"] >= 18]
            if kind == "elections":
                if len(adults) == 2 and g.random() < 0.5:
                    adults[g.integers(0, 2)]["makes_marriage_allowance_election"] = True
                continue
            for p in adults:
                if p.get("employment_income", 0) > 45_000:
                    p["employment_income"] = float(np.round(p["employment_income"] / 5, 2))
                    p["employee_pension_contributions"] = min(p.get("employee_pension_contributions", 0), p["employment_income"])
                for name, q, top in [(STEP2[0], 0.15, 900), (STEP2[1], 0.15, 4_000), (STEP2[2], 0.1, 700), ("payroll_giving", 0.15, 500), ("statutory_sick_pay", 0.1, 1_500), ("statutory_maternity_pay", 0.05, 4_000), ("employer_pension_contributions", 0.3, 30_000)]:
                    if g.random() < q:
                        p[name] = float(np.round(g.uniform(1, top), 2))
    sim, nations = build(year, homes)
    got = np.asarray(sim.calculate(PAY, year), dtype=float)
    f = gather(sim, year, nations)
    if kind == "deductions":
        f["loss"] = f["loss"] + sum(np.asarray(sim.calculate(n, year), dtype=float) for n in STEP2)
    law = payment(f, params(year, from_model(sim, year)))
    ok = np.ones(len(got), dtype=bool)
    if kind == "elections":  # leave out elections that s. 55C(1)(c) bars with the relief too
        allowed = np.asarray(sim.calculate("meets_marriage_allowance_income_conditions", year), dtype=bool)
        ok = (f["gives"] == 0) | allowed
    raise AssertionError("\n".join(verdict(f"{year} {kind} left out {(~ok).sum()}", np.where(ok, got, 0), np.where(ok, law, 0), f)))


@pytest.mark.parametrize("year", [2025, 2029])
@pytest.mark.parametrize("wrong", [None, 0.0, 1.3])
def test_entries(year, wrong):
    homes = draw(year, 260, 900)
    sim, nations = build(year, homes)
    f = gather(sim, year, nations)
    law = payment(f, params(year, from_model(sim, year)))
    out = []
    for names in [("income_tax",), ("income_tax_pre_charges",), ("personal_allowance",), ("allowances",), ("earned_income_tax", "savings_income_tax", "dividend_income_tax", "property_income_tax"), ("total_income",), ("marriage_allowance_tax_reduction",), ("adjusted_net_income",), ("net_income",)]:
        if wrong and names[0] in ("adjusted_net_income", "net_income", "total_income"):
            continue
        held = {n: np.asarray(sim.calculate(n, year), dtype=float) * (1 if wrong is None else wrong) for n in names}
        flat, new = 0, []
        for nation, fams in homes:
            made = []
            for fam in fams:
                made.append([])
                for p in fam:
                    made[-1].append({**p, **{n: float(v[flat]) for n, v in held.items()}})
                    flat += 1
            new.append((nation, made))
        s2, _ = build(year, new)
        got = np.asarray(s2.calculate(PAY, year), dtype=float)
        out += verdict(f"{year} x{wrong} {names[0]}", got, law, f, 1)
    raise AssertionError("\n".join(out))
