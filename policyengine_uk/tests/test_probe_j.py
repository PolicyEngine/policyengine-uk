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
V = [C, "universal_credit", "council_tax_reduction_working_age_has_universal_credit", "council_tax_reduction_working_age_applicable_amount", "council_tax_reduction_working_age_applicable_income"]


def scot(people, tax=975, country="SCOTLAND", band="D", rent=0, savings=0, claim=True, **bu):
    return dict(people=people, bu=dict(would_claim_uc=claim, would_claim_council_tax_reduction=True, **bu),
        hh=dict(country=country, region=country, council_tax_band=band, council_tax=tax, rent=rent, savings=savings))


def cases():
    w = lambda pay, h=11, age=40, **k: dict(age=age, employment_income=pay, weekly_hours=h, **k)
    return {
        "report P1a": scot([w(20_000, 35), dict(age=40)], 1_640, band="E", uc_maximum_amount=16_790, uc_earned_income_before_work_allowance=23_000, uc_unearned_income=0),
        "report P1b": scot([w(6_000, 12, 35)], 1_000, claim=False, universal_credit=1_158.12, uc_maximum_amount=4_938.12),
        "pension worked": scot([dict(age=58, private_pension_income=9_000)], rent=6_000),
        "5600": scot([w(5_600)]), "5600 no claim": scot([w(5_600)], claim=False),
        "lone 4680": scot([w(4_680, 10, 30), dict(age=5)]), "lone 4680 no claim": scot([w(4_680, 10, 30), dict(age=5)], claim=False, child_tax_credit=0, working_tax_credit=0),
        "12000 rent 6000": scot([w(12_000, 25)], rent=6_000), "no pay": scot([dict(age=40)]), "savings 8000": scot([w(5_600)], savings=8_000),
        "entered 0": scot([w(5_600)], universal_credit=0), "entered tiny": scot([w(6_000)], universal_credit=0.01),
        "cap 2710": scot([w(3_000)], uc_maximum_amount=18_000, uc_benefit_cap_reduction=2_710), "cap 1000 family": scot([w(3_000)], uc_maximum_amount=18_000, uc_benefit_cap_reduction=1_000),
        "cap all": scot([w(3_000)], uc_maximum_amount=18_000, uc_benefit_cap_reduction=30_000),
        "savings 17000 entered": scot([w(5_600)], savings=17_000, universal_credit=1_000),
        "pensioner": scot([dict(age=75, state_pension=9_000)]),
        "wales 5600": scot([w(5_600)], country="WALES"),
    }


def test_a_2021():
    c = cases()
    show(table(2021, list(c), list(c.values()), V))


def test_b_other_years():
    c = cases(); rows = []
    for y in (2015, 2018, 2022):
        k = ["report P1a", "report P1b", "5600", "5600 no claim", "lone 4680", "wales 5600", "pensioner"]
        rows += table(y, k, [c[i] for i in k], V)
    show(rows)


def test_c_reform_and_order():
    c = cases()
    r = {"gov.dwp.universal_credit.means_test.reduction_rate": {"2021": 0.55}}
    k = ["5600", "12000 rent 6000", "report P1b"]
    rows = table(2021, k, [c[i] for i in k], V, reform=r)
    k = ["5600", "pension worked", "lone 4680", "lone 4680 no claim", "12000 rent 6000", "pensioner", "wales 5600", "no pay", "savings 8000"]
    c["lone 4680 no claim"]["bu"].pop("child_tax_credit"); c["lone 4680 no claim"]["bu"].pop("working_tax_credit")
    rows += [x + " together" for x in table1(2021, k, [c[i] for i in k], V)]
    show(rows)
