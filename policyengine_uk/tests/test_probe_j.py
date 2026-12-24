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
        H[f"h{i}"] = {"members": names, **{k: {year: v} for k, v in f["hh"].items()}}
    s = {"people": P, "benunits": B, "households": H}
    return Simulation(situation=s, reform=reform)


def table(year, labels, fams, variables, reform=None):
    s = sim(year, fams, reform)
    out = {}
    for v in variables:
        ent = s.tax_benefit_system.variables[v].entity.key
        x = np.asarray(s.calculate(v, year))
        if ent == "person":
            x = np.asarray(s.calculate(v, year, map_to="benunit"))
        out[v] = x
    return [
        f"{year} {l}: " + " | ".join(f"{float(out[v][i]):.4f}" for v in variables)
        for i, l in enumerate(labels)
    ]


def show(rows):
    raise AssertionError("\n" + "\n".join(rows))


A = "council_tax_reduction_local_working_age_child_amounts"
V = [A, "council_tax_reduction_applicable_amount", "council_tax_reduction"]


def fam(la, ages, pension=12_000, tax=2_000, flags=None, parent=None, **bu):
    kids = [dict(age=a) for a in ages]
    for i, f in (flags or {}).items():
        kids[i].update(f)
    return dict(
        people=[dict(age=40, private_pension_income=pension, **(parent or {})), *kids],
        bu=dict(would_claim_uc=False, would_claim_council_tax_reduction=True, **bu),
        hh=dict(region="LONDON", local_authority=la, tenure_type="OWNED_OUTRIGHT", council_tax=tax, savings=0),
    )


def test_a_report_families():
    rows = table(2025, ["7,4,3", "10,4,3", "3,4,7", "7,4,3 pension 0", "tax 0", "none"],
        [fam("NEWHAM", [7, 4, 3]), fam("NEWHAM", [10, 4, 3]), fam("NEWHAM", [3, 4, 7]),
         fam("NEWHAM", [7, 4, 3], pension=0), fam("NEWHAM", [7, 4, 3], tax=0), fam("NEWHAM", [])], V)
    show(rows)


def test_b_years():
    rows = []
    for y, ages in ((2016, [8, 5, 3]), (2017, [8, 5, 0]), (2018, [1, 0, 0]), (2019, [2, 1, 0]), (2025, [7, 4, 3]), (2026, [8, 5, 4])):
        las = ["MERTON", "KINGSTON_UPON_THAMES", "NEWHAM", "WESTMINSTER", "OXFORD", "BIRMINGHAM"]
        rows += table(y, [f"{l} {ages}" for l in las], [fam(l, ages) for l in las], V)
    show(rows)


def test_c_exceptions_mixed():
    mb = {"child_limit_multiple_birth_exception": True}
    fams = [fam("NEWHAM", [7, 4, 4], flags={1: mb}), fam("NEWHAM", [7, 4, 4], flags={2: mb}), fam("NEWHAM", [7, 4, 4]),
            fam("KINGSTON_UPON_THAMES", [7, 4, 4], flags={1: mb}), fam("NEWHAM", [4, 4, 4], flags={0: mb, 1: mb}),
            fam("NEWHAM", [7, 4, 3], flags={2: {"dla_sc_category": "HIGHER"}}), fam("NEWHAM", [7, 4, 3], would_claim_xx=0) if False else fam("MERTON", [7, 4, 3])]
    labs = ["twin1 flagged", "twin2 flagged", "no flag", "Kingston twin", "triplets", "third disabled", "Merton"]
    rows = table(2025, labs, fams, V)
    rows += [r + " (reversed)" for r in table(2025, labs[::-1], fams[::-1], V)]
    show(rows)


def test_d_reform_and_pensioner_uc():
    lim = "gov.local_authorities.newham.council_tax_reduction.working_age.applicable_amount.child_limit"
    f = [fam("NEWHAM", [7, 4, 3], pension=20_000)]
    rows = table(2025, ["base"], f, V)
    rows += table(2025, ["limit 3"], f, V, reform={lim: {"2025": 3}})
    rows += table(2025, ["limit 0"], f, V, reform={lim: {"2025": 0}})
    p = fam("NEWHAM", [7]); p["people"][0]["age"] = 70
    u = fam("NEWHAM", [7, 4, 3]); u["bu"]["would_claim_uc"] = True
    rows += table(2025, ["pensioner", "UC"], [p, u], V)
    show(rows)
