import numpy as np
from policyengine_uk import Simulation


def sim(year, fams, reform=None):
    """fams: list of dict(people=[dict], bu=dict, hh=dict); one unit and home each."""
    P, B, H = {}, {}, {}
    for i, f in enumerate(fams):
        names = []
        for j, p in enumerate(f["people"]):
            n = f"p{i}_{j}"
            P[n] = {k: {year: v} for k, v in p.items()}
            names.append(n)
        B[f"b{i}"] = {"members": names, **{k: {year: v} for k, v in f.get("bu", {}).items()}}
        names = list(names)
        for j, p in enumerate(f.get("others", [])):
            n = f"o{i}_{j}"
            P[n] = {k: {year: v} for k, v in p.items()}
            B[f"bo{i}_{j}"] = {"members": [n], "would_claim_uc": {year: False}}
            names.append(n)
        H[f"h{i}"] = {"members": names, **{k: {year: v} for k, v in f["hh"].items()}}
    s = {"people": P, "benunits": B, "households": H}
    return Simulation(situation=s, reform=reform)


def table(year, labels, fams, variables, reform=None):
    s = sim(year, fams, reform)
    first = [k for k, f in enumerate(fams) for _ in range(1 + len(f.get("others", [])))]
    head = [first.index(i) for i in range(len(fams))]
    out = {}
    for v in variables:
        ent = s.tax_benefit_system.variables[v].entity.key
        x = np.asarray(s.calculate(v, year))
        if ent == "person":
            x = np.asarray(s.calculate(v, year, map_to="benunit"))
        out[v] = x if ent == "household" else x[head]
    return [
        f"{year} {l}: " + " | ".join(f"{float(out[v][i]):.4f}" for v in variables)
        for i, l in enumerate(labels)
    ]


def show(rows):
    raise AssertionError("\n" + "\n".join(rows))


V = ["universal_credit", "council_tax_reduction_assessable_capital", "newham_council_tax_reduction_non_dep_deductions", "council_tax_reduction"]
W = "gov.local_authorities.newham.council_tax_reduction.means_test."


def fam(la="NEWHAM", savings=0, tax=1_000, person=None, extra=(), **bu):
    return dict(people=[dict(age=40, **(person or {})), *extra],
        bu=dict(would_claim_council_tax_reduction=True, claims_all_entitled_benefits=True, **bu),
        hh=dict(country="ENGLAND", region="LONDON", local_authority=la, tenure_type="OWNED_OUTRIGHT", council_tax=tax, savings=savings))


def vars_(s):
    return [v for v in V if v in s]


def test_a_report():
    from policyengine_uk.system import system
    vs = [v for v in V if v in system.variables]
    esa = dict(would_claim_uc=False, council_tax_reduction_relevant_income_based_benefit=True)
    rows = [str(vs)]
    for y in (2015, 2017, 2024, 2025, 2026):
        c = {f"uc {s}": fam(savings=s, would_claim_uc=True) for s in (5_999.99, 6_000, 6_000.01, 8_000, 15_999.99, 16_000, 16_000.01)}
        c |= {f"ib {s}": fam(savings=s, **esa) for s in (8_000, 20_000)}
        rows += table(y, list(c), list(c.values()), vs)
    show(rows)


def test_b_supplied_and_places():
    from policyengine_uk.system import system
    vs = [v for v in V if v in system.variables]
    up = dict(would_claim_uc=True, uc_maximum_amount=5_000, universal_credit=2_912, uc_unearned_income=2_088)
    rows = []
    for y in (2018, 2019, 2025, 2026):
        ls = ["NEWHAM", "MERTON", "KINGSTON_UPON_THAMES", "WESTMINSTER", "OXFORD"]
        rows += table(y, ls, [fam(l, savings=20_000, tax=2_000, **up) for l in ls], vs)
    rows += table(2025, ["reform off"], [fam(savings=20_000, tax=2_000, **up)], vs, reform={W + "disregards_universal_credit_applicants_capital": {"2025": False}})
    rows += table(2025, ["reform off 8000 ib"], [fam(savings=8_000, would_claim_uc=False, council_tax_reduction_relevant_income_based_benefit=True)], vs, reform={W + "disregards_passported_applicants_capital": {"2025": False}})
    show(rows)


def test_c_non_dependants():
    rows = []
    esa = dict(would_claim_uc=False, council_tax_reduction_relevant_income_based_benefit=True)
    for y in (2015, 2024, 2025, 2026):
        c = {}
        for w in (182.99, 183, 316, 394):
            f = fam(savings=8_000 if y == 2025 else 0, **esa); f["others"] = [dict(age=30, employment_income=w * 52, weekly_hours=16)]
            c[f"{w}"] = f
        f = fam(savings=0, tax=2_000, **esa); f["others"] = [dict(age=20, current_education="TERTIARY")]; c["student"] = f
        f = fam(savings=0, tax=2_000, **esa); f["others"] = [dict(age=20)]; c["idle"] = f
        rows += table(y, list(c), list(c.values()), V[2:])
    show(rows)
