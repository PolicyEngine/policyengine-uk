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


def table1(year, labels, fams, variables, reform=None):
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


def table(year, labels, fams, variables, reform=None):
    return [table1(year, [l], [f], variables, reform)[0] for l, f in zip(labels, fams)]


def show(rows):
    raise AssertionError("\n" + "\n".join(rows))


C = "council_tax_reduction"
V = ["carer_support_payment", "council_tax_reduction_applicable_income", "council_tax_reduction_applicable_amount", C]


def fam(people, country="SCOTLAND", la=None, tax=2_000, rent=0, savings=0, married=None, **bu):
    hh = dict(country=country, region="LONDON" if country == "ENGLAND" else country, council_tax=tax, savings=savings, rent=rent)
    if la: hh["local_authority"] = la
    if rent: hh["tenure_type"] = "RENT_FROM_COUNCIL"
    return dict(people=people, bu=dict(would_claim_council_tax_reduction=True, **({} if married is None else {"is_married": married}), **bu), hh=hh)


def one(sp, pp, age=70, hours=35, **k):
    return dict(age=age, state_pension=sp, private_pension_income=pp, care_hours=hours, **k)


def test_a_report():
    c = {"couple worked": fam([dict(age=70, state_pension=15_000), dict(age=70, state_pension=7_400, care_hours=35)], married=False),
         "partial": fam([one(3_943.68, 14_000)]), "equal": fam([one(4_495.40, 14_000)]), "6000": fam([one(6_000, 14_000)]),
         "35000": fam([one(6_000, 35_000)]), "savings 20000": fam([one(6_000, 14_000)], savings=20_000),
         "entered 0": fam([one(3_943.68, 14_000, carer_support_payment=0)]), "entered 1000": fam([one(3_943.68, 14_000, carer_support_payment=1_000)]), "entered 5000": fam([one(3_943.68, 14_000, carer_support_payment=5_000)]),
         "not carer": fam([one(3_943.68, 14_000, hours=0)]),
         "two carers": fam([one(3_943.68, 20_000), one(6_000, 0)], married=False),
         "England": fam([one(3_943.68, 14_000, age=72)], country="ENGLAND"), "Wales": fam([one(3_943.68, 14_000)], country="WALES"),
         "ESA": fam([one(0, 14_000, esa_contrib=2_600)]),
         "Merton WA entered": fam([dict(age=40, private_pension_income=7_000, care_hours=35, state_pension=3_943.68, carer_support_payment=1_000)], country="ENGLAND", la="MERTON", would_claim_uc=False)}
    rows = table(2026, list(c), list(c.values()), V)
    k = ["partial", "equal", "6000", "35000", "savings 20000", "England", "Wales"]
    rows += [r + " together" for r in table1(2026, k, [c[i] for i in k], V)]
    for y in (2023, 2024, 2025):
        k = ["partial", "6000", "England"]
        rows += table(y, k, [c[i] for i in k], V)
    show(rows)


def test_b_step():
    v = ["guarantee_credit", "carer_support_payment", "housing_benefit", C, "winter_heating_payment", "tv_licence", "household_net_income"]
    f = [fam([one(3_943.68, p), dict(age=70)], rent=6_000) for p in (18_500, 19_000)]
    show(table(2026, ["18500", "19000"], f, v))
