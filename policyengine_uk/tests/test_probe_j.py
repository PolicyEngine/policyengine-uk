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


D = "council_tax_reduction_working_age_childcare_deduction"
V = ["council_tax_reduction_working_age_earnings_disregard", D, "council_tax_reduction_applicable_income", "council_tax_reduction_applicable_amount", "council_tax_reduction"]


def fam(la="MERTON", pay=19_000, hours=25, kids=((3, 9_000),), tax=1_500, partner=None, parent=None, savings=0, **bu):
    people = [dict(age=35, employment_income=pay, weekly_hours=hours, **(parent or {}))]
    if partner is not None:
        people.append(partner)
    people += [dict(age=a, childcare_expenses=c) for a, c in kids]
    return dict(people=people, bu=dict(would_claim_uc=False, would_claim_council_tax_reduction=True, **bu),
        hh=dict(region="LONDON", local_authority=la, tenure_type="OWNED_OUTRIGHT", council_tax=tax, savings=savings))


def test_a_report():
    e = dict(age=36, pip_dl_category="STANDARD")
    cases = {
        "worked": fam(), "no care": fam(kids=((3, 0),)),
        "PIP partner flag": fam(pay=12_500, hours=16, partner=dict(e, is_disabled_for_benefits=True)),
        "PIP partner no flag": fam(pay=12_500, hours=16, partner=e),
        "age15 2600": fam(kids=((15, 2_600),)), "age15 9099": fam(kids=((15, 9_099),)), "age16 2600": fam(kids=((16, 2_600),)),
        "low pay": fam(pay=10_000, parent=dict(private_pension_income=1_500)),
        "Newham": fam("NEWHAM"), "Kingston": fam("KINGSTON_UPON_THAMES"), "Westminster": fam("WESTMINSTER"),
    }
    show(table(2026, list(cases), list(cases.values()), V))


def test_b_limits():
    cases = {
        "9100": fam(kids=((3, 9_100),)), "9100.01": fam(kids=((3, 9_100.01),)), "20000 one": fam(kids=((3, 20_000),)),
        "20000 two": fam(kids=((3, 10_000), (4, 10_000)), pay=30_000), "one of two paid": fam(kids=((3, 20_000), (4, 0)), pay=30_000),
        "neg": fam(kids=((3, -500),)), "neg second": fam(kids=((3, 5_000), (4, -5_000))),
        "16h": fam(hours=16), "15.99h": fam(hours=15.99), "0 pay": fam(pay=0, hours=0),
        "couple other idle": fam(partner=dict(age=30)), "couple both 16": fam(partner=dict(age=30, weekly_hours=16, employment_income=1_000)),
        "savings 14000": fam(savings=14_000), "savings 17000": fam(savings=17_000),
    }
    show(table(2026, list(cases), list(cases.values()), V))


def test_c_years_and_premium():
    rows = []
    for y in (2022, 2023, 2024, 2025, 2026):
        las = ["MERTON", "NEWHAM", "KINGSTON_UPON_THAMES"]
        rows += table(y, las, [fam(l) for l in las], V)
        c = lambda l, on: fam(l, pay=11_000, hours=16, kids=((3, 0),), partner=dict(age=30), **({"council_tax_reduction_family_premium_protected": True} if on else {}))
        if y == 2026:
            for l in las:
                rows += table(y, [l + " prot", l + " unprot"], [c(l, True), c(l, False)], V)
    show(rows)
