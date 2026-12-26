"""Throwaway table: Marriage Allowance couples at the allowance."""
import numpy as np, pytest
from policyengine_uk import Simulation
from policyengine_uk.tests.test_cps_marriage_tax_reforms import FULL_TRANSFER_ALL, changes
PAY = "low_earners_pension_payment"; Y = 2025
SC = ([0, 2827, 14921, 31092], [.19, .20, .21, .42])
def tax(w, a, scot):
    x = max(0, w - a)
    cuts, rates = SC if scot else ([0, 37700], [.2, .4])
    return sum(r * max(0, min(x, cuts[i + 1] if i + 1 < len(cuts) else 1e9) - cuts[i]) for i, r in enumerate(rates)), x <= (31092 if scot else 37700)
def expected(w, c, role, e, scot):
    def t(v):
        a = 12570 - (1260 if e and role == "giver" else 0)
        v_, ok = tax(v, a, scot)
        return max(0, v_ - (252 if e and role == "taker" and ok else 0))
    return max(0, .2 * c - max(0, t(w) - t(w - c)))
def sim_of(pairs, region, **k):
    people, ben, hh = {}, {}, {}
    for i, (g, cg, r, cr, extra) in enumerate(pairs):
        people[f"g{i}"] = {a: {Y: b} for a, b in dict(age=40, employment_income=g, employee_pension_contributions=cg).items()}
        people[f"r{i}"] = {a: {Y: b} for a, b in dict(age=40, employment_income=r, employee_pension_contributions=cr, **extra).items()}
        m = [f"g{i}", f"r{i}"]; ben[f"b{i}"] = dict(members=m, is_married={Y: True}); hh[f"h{i}"] = dict(members=m, region={Y: region})
    return Simulation(situation=dict(people=people, benunits=ben, households=hh), **k)
GS = [5000, 11309.99, 11310, 11310.01, 11909.99, 11910.01, 12569.99, 12570, 12570.01, 13169.99, 13170.01]
RS = [12569.99, 12570.01, 13829.99, 13830.01, 14430.01, 30000, 43662.01, 50269.99, 50270.01]
def test_couples():
    out = []
    for region in ["LONDON", "WALES", "NORTHERN_IRELAND", "SCOTLAND"]:
        sc = region == "SCOTLAND"
        pairs = [(g, cg, r, cr, {}) for g in GS for r in RS for cg, cr in ((600, 0), (0, 600), (600, 600))]
        s = sim_of(pairs, region); a = np.asarray(s.calculate(PAY, Y)); e = np.asarray(s.calculate("makes_marriage_allowance_election", Y))
        rel = np.asarray(s.calculate("marriage_allowance_relinquished", Y)); bad = []
        el = [bool(rel[2 * i] > 0) for i in range(len(pairs))]
        for i, (g, cg, r, cr, _) in enumerate(pairs):
            for j, (w, c, role) in enumerate(((g, cg, "giver"), (r, cr, "taker"))):
                x = expected(w, c, role, el[i], sc)
                if abs(a[2 * i + j] - x) > .02: bad.append(f"g{g:.2f}/{cg} r{r:.2f}/{cr} {role} elect{int(el[i])} other{int(rel[2*i+1]>0)} own {x:.2f} head {a[2*i+j]:.2f}")
        out.append(f"{region}: couples {len(pairs)} electing {sum(el)} paid {int((a > 0).sum())} differ {len(bad)}")
        out += ["  " + b for b in bad[:7]]
    pytest.fail("\n".join(out))
def test_reader():
    rng = np.random.default_rng(3); out = []
    pairs = [(int(rng.integers(0, 14000)), int(rng.integers(0, 3000)), int(rng.integers(38000, 56000)), int(rng.integers(500, 9000)),
              dict(personal_pension_contributions=int(rng.integers(500, 9000)), dividend_income=int(rng.choice([0, 9000, 20000])), savings_interest_income=int(rng.choice([0, 6000])))) for _ in range(300)]
    pairs = [(g, min(c, g), r, cr, x) for g, c, r, cr, x in pairs]
    for region in ["LONDON", "SCOTLAND"]:
        for name, k in (("current law", {}), ("CPS full transfer", dict(reform=changes(FULL_TRANSFER_ALL)))):
            r = []
            for f in (None, lambda p, t: used.append(1) or p("allowances", t)):
                s = sim_of(pairs, region, **k); used = []
                scope = list(s.tax_benefit_system.variables[PAY].formulas.values())[0].__globals__
                shared = scope["effective_income_tax_allowances"]
                if f: scope["effective_income_tax_allowances"] = f
                r.append(np.asarray(s.calculate(PAY, Y)))
                scope["effective_income_tax_allowances"] = shared
                assert not f or used
            out.append(f"{region} {name}: paid {int((r[0] > 0).sum())}, moved by the shared reader {int((r[0] != r[1]).sum())}")
    pytest.fail("\n".join(out))
