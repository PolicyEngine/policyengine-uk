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


C = "council_tax_reduction"
WI = "council_tax_reduction_working_age_applicable_income"


def scot(band, tax, inc=None, people=None, country="SCOTLAND", savings=0, **bu):
    b = dict(would_claim_uc=False, would_claim_council_tax_reduction=True, **bu)
    if inc is not None:
        b[WI] = inc
    return dict(people=people or [dict(age=40)], bu=b,
        hh=dict(country=country, region=country, council_tax_band=band, council_tax=tax, savings=savings))


def test_a_breakeven_sweep():
    rows = []
    for y, v in ((2026, "household_energy_payment"), (2022, "ebr_council_tax_rebate")):
        fams = []
        div = {"E": 1.075, "F": 1.125, "G": 1.175, "H": 1.225}
        for k in range(300):
            band = "EFGH"[k % 4]
            tax = round(1_700 + 3.17 * k, 2)
            m = round(tax - tax / div[band], 2)
            # income at which the withdrawal equals the maximum to the penny
            fams.append(scot(band, tax, round(16_692 + m * 5, 2)))
        s = sim(y, fams)
        ctr, pay = np.asarray(s.calculate(C, y)), np.asarray(s.calculate(v, y))
        rows.append(f"{y} max award {ctr.max():.6f}, awards {(ctr > 0).sum()}, payments {(pay > 0).sum()}")
        # £1 a year less income: 20p or so
        fams2 = [scot(f["hh"]["council_tax_band"], f["hh"]["council_tax"], f["bu"][WI] - 1) for f in fams]
        s = sim(y, fams2)
        ctr, pay = np.asarray(s.calculate(C, y)), np.asarray(s.calculate(v, y))
        rows.append(f"{y} £1 below: min {ctr.min():.6f} max {ctr.max():.6f}, payments {(pay > 0).sum()}")
    show(rows)


def test_b_report():
    pay = [C, "household_energy_payment"]
    c = {"zero F": scot("F", 1_935.18, 17_767.10), "341.80 a week": scot("F", 1_950, 341.80 * 52),
         "band D same": scot("D", 1_935.18, 17_767.10), "wales F": scot("F", 1_935.18, 17_767.10, country="WALES"),
         "321 F": scot("F", 1_950, 16_692), "0 bill": scot("F", 0, 0), "neg inc": scot("F", 1_950, -100), "savings 16000": scot("F", 1_950, 16_692, savings=16_000), "savings 16001": scot("F", 1_950, 16_692, savings=16_001),
         "worked": scot("F", 2_600, people=[dict(age=40, employment_income=12_000, weekly_hours=18), dict(age=40, employment_income=12_000, weekly_hours=18)])}
    rows = table(2026, list(c), list(c.values()), pay)
    rows += table(2022, list(c)[:5], list(c.values())[:5], [C, "ebr_council_tax_rebate"])
    rows += table(2016, list(c)[4:5], list(c.values())[4:5], [C])
    p = "gov.local_authorities.scotland.council_tax_reduction.bands_e_to_h."
    rows += table(2026, ["reform off"], [scot("F", 1_950, 16_692)], [C], reform={p + "in_effect": {"2026": False}})
    rows += table(2026, ["reform threshold 400"], [scot("F", 1_950, 400 * 52)], [C], reform={p + "income_threshold.single": {"2026": 400}})
    show(rows)


def test_c_uc_2021():
    two = lambda: [dict(age=40), dict(age=40)]
    base = dict(uc_earned_income_before_work_allowance=23_000, uc_unearned_income=0, council_tax_reduction_working_age_earned_income=23_000)
    def f(mx, claim, **k):
        x = scot("E", 1_640, people=two(), uc_maximum_amount=mx, **base, **k); x["bu"]["would_claim_uc"] = claim; return x
    c = {"modelled 0 paid 2300": f(14_490, True, universal_credit=2_300, uc_deductions=0), "modelled 1300 paid 2300": f(15_790, True, universal_credit=2_300, uc_deductions=0),
         "modelled 2300": f(16_790, True), "paid 2300 no claim": f(16_790, False, universal_credit=2_300), "no claim, none paid": f(16_790, False), "paid 2000 + 300 deducted": f(16_790, True, universal_credit=2_000, uc_deductions=300)}
    v = [C, "universal_credit", "council_tax_reduction_universal_credit_award"]
    rows = table(2021, list(c), list(c.values()), v)
    rows += [r + " rev" for r in table(2021, list(c)[::-1], list(c.values())[::-1], v)]
    show(rows)
