import importlib
import numpy as np
from policyengine_uk import Simulation

Y = 2026
D = "council_tax_reduction_tax_deduction"
O = "council_tax_reduction_income_tax_on_other_counted_income"
T = "income_tax_before_winter_fuel_payment_charge"


def situation(seed, n, entered):
    r = np.random.default_rng(seed)
    m = lambda hi, p: int(r.integers(1, hi)) if r.random() < p else 0
    S = {"people": {}, "benunits": {}, "households": {}}
    for i in range(n):
        names = []
        big = r.random() < 0.3
        gap = r.random() < 0.15
        for j in range(int(r.integers(1, 3))):
            pen = int(r.integers(6_000, 90_000 if big else 30_000))
            share = min(m(6_000, 0.4), pen)
            prof = m(15_000, 0.3)
            loss = r.random() < 0.05
            p = dict(
                age=70 if not (gap and j) else 44,
                private_pension_income=pen,
                part_2_capital_income=share,
                part_2_capital_income_in_private_pension=share,
                part_2_capital_value=10_000 if j == 0 else 0,
                employment_income=m(90_000 if big else 15_000, 0.35),
                self_employment_income=-m(5_000, 1) if loss else m(20_000, 0.2),
                savings_interest_income=m(60_000 if big else 8_000, 0.35),
                dividend_income=m(10_000, 0.25),
                other_investment_income=m(6_000, 0.15),
                miscellaneous_income=m(4_000, 0.15),
                property_income=prof,
                property_finance_costs=m(15_000, 0.6) if prof else 0,
                uses_property_allowance=False,
                married_couples_allowance=m(10_000, 0.05),
                personal_pension_contributions=m(80_000, 0.1),
            )
            if entered:
                p["income_tax_charges"] = m(3_000, 0.4)
                p[T] = int(r.integers(0, 12_000))
            names.append(f"a{i}_{j}")
            S["people"][names[-1]] = p
        for c in range(int(r.integers(0, 3)) if r.random() < 0.6 else 0):
            names.append(f"c{i}_{c}")
            S["people"][names[-1]] = dict(age=4 + c)
        S["benunits"][f"b{i}"] = dict(members=names, is_married=len(names) > 1 and names[1][0] == "a",
                                      would_claim_uc=False, would_claim_child_benefit=True)
        S["households"][f"h{i}"] = dict(members=names, region=["SOUTH_EAST", "WALES", "SCOTLAND"][i % 3], council_tax=4_000)
    for g in S.values():
        for e in g.values():
            for k in list(e):
                if k != "members":
                    e[k] = {Y: e[k]}
    return S


def run(S, version=None):
    sim = Simulation(situation=S)
    if version:
        for name, part in ((D, "ded"), (O, "oth")):
            v = sim.tax_benefit_system.variables[name]
            old = getattr(importlib.import_module(f"policyengine_uk.tests.zz_{version}_{part}"), name)
            for start in v.formulas:
                v.formulas[start] = old.formula
    return sim


def test_probe():
    out = []
    for entered in (False, True):
        for seed in (1, 2):
            S = situation(seed, 1200, entered)
            new = run(S)
            d = {k: np.asarray(run(S, k).calculate(D, Y), float) for k in ("head", "main")}
            b = lambda v: np.asarray(new.calculate(v, Y), float)
            d["new"] = b(D)
            mem = b("is_council_tax_reduction_applicant_or_partner")
            tot = lambda v: np.asarray(new.map_result(b(v) * mem, "person", "benunit", how="sum"), float)
            country = np.array([["E", "W", "S"][i % 3] for i in range(1200)])
            notional = np.where(country == "S", tot("council_tax_reduction_scotland_self_employment_deductions"), tot("pension_credit_self_employment_deductions"))
            tax_only = d["new"] - notional - tot("ni_class_1_employee")
            t, c = tot(T), tot("income_tax_charges")
            pens = b("council_tax_reduction_pensioner") > 0
            ok = pens
            out.append(("entered", entered, "seed", seed, "pensioner", int(pens.sum()), "charged", int((c > 0).sum())))
            out.append((" neg", int((tax_only[ok] < -0.05).sum()), "over T", int((tax_only > np.maximum(0, t) + 0.05)[ok].sum()),
                        "over T-C", int((tax_only > np.maximum(0, t - c) + 0.05)[ok].sum())))
            for k in ("head", "main"):
                x = d["new"] - d[k]
                up, dn = np.flatnonzero(x > 0.05), np.flatnonzero(x < -0.05)
                out.append((" vs", k, "up", len(up), "down", len(dn), "max", x.max().round(2), "min", x.min().round(2), "nonpens", int(((abs(x) > 0.05) & ~pens).sum())))
                if k == "head":
                    for i in list(up[:3]) + list(dn[:3]):
                        out.append(("   ", i, country[i], {q: {a: z[Y] for a, z in S["people"][q].items() if z[Y]} for q in S["benunits"][f"b{i}"]["members"] if q[0] == "a"},
                                    "kids", sum(q[0] == "c" for q in S["benunits"][f"b{i}"]["members"]), d["main"][i].round(2), d["head"][i].round(2), d["new"][i].round(2), "T,C", t[i].round(2), c[i].round(2)))
    raise SystemExit("\n".join(map(str, out))) if False else AssertionError("\nZZ " + "\nZZ ".join(map(str, out)))
