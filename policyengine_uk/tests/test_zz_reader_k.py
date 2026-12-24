"""Throwaway reader table. Not for merging."""
import json
from pathlib import Path
import pytest
from policyengine_uk import Simulation

T = []


def sim(people, year, country="ENGLAND", bu=None, hh=None, units=None, reform=None):
    y = str(year)
    f = lambda d: {k: ({y: v}) for k, v in d.items()}
    names = [f"p{i}" for i in range(len(people))]
    region = {"ENGLAND": "LONDON", "SCOTLAND": "SCOTLAND", "WALES": "WALES", "NORTHERN_IRELAND": "NORTHERN_IRELAND"}[country]
    s = {
        "people": {n: f(p) for n, p in zip(names, people)},
        "benunits": {"b": {"members": names, **f(bu or {})}},
        "households": {"h": {"members": names, **f({"region": region, **(hh or {})})}},
    }
    return Simulation(situation=s, reform=reform) if reform else Simulation(situation=s)


def g(s, v, y):
    r = [round(float(x), 2) if not isinstance(x, (bool, str)) else x for x in s.calculate(v, y)]
    return r[0] if len(r) == 1 else r


def row(name, fn):
    try:
        T.append(f"{name}: {fn()}")
    except Exception as e:
        T.append(f"{name}: ERR {type(e).__name__} {str(e)[:250]}")


def wtc(year=2024, country="ENGLAND", age=35, uc=False, hours=30, inc=10000, rep=1000, vs=("working_tax_credit", "child_tax_credit"), kids=0, bu=None, extra=None):
    ppl = [{"age": age, "weekly_hours": hours, "employment_income": inc, "working_tax_credit_reported": rep, **({"child_tax_credit_reported": 1000} if kids else {}), **(extra or {})}]
    ppl += [{"age": 8} for _ in range(kids)]
    b = dict(bu or {})
    if uc is not None:
        b["would_claim_uc"] = uc
    s = sim(ppl, year, country, b)
    return [g(s, v, year) for v in vs]


def test_table():
    row("WTC 2024 hand 2611.55; uc False", lambda: wtc())
    row("  uc default", lambda: wtc(uc=None))
    row("  uc False, none reported", lambda: wtc(rep=0))
    row("  age 70, uc default, 1 child [WTC>0,CTC 0]", lambda: wtc(age=70, uc=None, kids=1))
    for c in ("ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"):
        row(f"  uc default {c} 2015..2025 [WTC,CTC], 1 child", lambda: [wtc(y, c, uc=None, kids=1) for y in (2015, 2016, 2017, 2018, 2024, 2025)])
        row(f"  uc False   {c} 2015..2025 [WTC,CTC], 1 child", lambda: [wtc(y, c, uc=False, kids=1) for y in (2015, 2017, 2018, 2024, 2025)])

    def worker(h1, h2, kid):
        ppl = [{"age": 35, "weekly_hours": h1, "employment_income": 5000, "working_tax_credit_reported": 1000}, {"age": 35, "weekly_hours": h2}]
        if kid:
            ppl.append({"age": 8})
        s = sim(ppl, 2024, bu={"would_claim_uc": False})
        return g(s, "WTC_worker_element", 2024)

    row("30h element couple+child (20,10)(16,14)(15,15)(16,13)(30,0)", lambda: [worker(*h, True) for h in ((20, 10), (16, 14), (15, 15), (16, 13), (30, 0))])
    row("30h element couple no child (16,16)(30,0)(29,29)", lambda: [worker(*h, False) for h in ((16, 16), (30, 0), (29, 29))])
    for h in (16, 30):
        row(f"both credits lone parent {h}h, income sweep [WTC,CTC]", lambda: {i: wtc(hours=h, inc=i, kids=1) for i in (0, 7955, 7956, 15000, 19991, 19995, 19996, 20100, 22000, 25000, 35000)})

    def limit(flag=None, on=(2,)):
        ppl = [{"age": 35, "child_tax_credit_reported": 1000}]
        for i, d in enumerate((20180110, 20190110, 20200110)):
            p = {"age": 2024 - 2018 - i, "date_of_birth": d}
            if flag and i in on:
                p[flag] = True
            ppl.append(p)
        return g(sim(ppl, 2024, bu={"would_claim_uc": False}), "CTC_child_element", 2024)

    row("CTC 3 children after 2017: none", limit)
    for f in ("multiple_birth", "adoption", "non_parental_caring", "non_consensual_conception", "continuation"):
        row(f"  {f}", lambda: limit(f"child_limit_{f}_exception"))

    def appl(**k):
        return wtc(extra=k, vs=("tax_credits_applicable_income", "working_tax_credit"))

    row("applicable income base", appl)
    for k in ("personal_pension_contributions", "employee_pension_contributions", "gift_aid"):
        row(f"  +5000 {k}", lambda: appl(**{k: 5000}))
    for k in ("private_pension_income", "savings_interest_income", "dividend_income", "property_income"):
        row(f"  +300 / +1000 {k}", lambda: [appl(**{k: v}) for v in (300, 1000)])
    for k in ("carers_allowance_reported", "attendance_allowance", "child_benefit_reported"):
        row(f"  +1000 {k}", lambda: appl(**{k: 1000}))

    def flags(**k):
        s = sim([{"age": 35, **k}], 2024)
        return [bool(g(s, v, 2024)) for v in ("would_claim_WTC", "would_claim_CTC", "claims_all_entitled_benefits", "would_claim_uc")]

    row("flags [WTC,CTC,all,uc]: none", flags)
    for k in ("child_tax_credit_reported", "working_tax_credit_reported", "universal_credit_reported", "housing_benefit_reported", "jsa_income_reported", "income_support_reported", "esa_income_reported"):
        row(f"  {k}", lambda: flags(**{k: 500}))

    def dla(age, m, y=2024, c="ENGLAND", **k):
        s = sim([{"age": 40}, {"age": age, "dla_m_category": m, "dla_sc_category": "HIGHER", **k}], y, c)
        return [g(s, v, y)[1] for v in ("dla_m", "dla_sc", "dla")] + [bool(s.calculate("uses_cdp", y)[1])]

    row("DLA mobility HIGHER ages 2,3; LOWER 4,5", lambda: [dla(2, "HIGHER"), dla(3, "HIGHER"), dla(4, "LOWER"), dla(5, "LOWER")])
    row("DLA Scotland transferred 2022; default 2024; default 2025 age 10,17,18; England 2025", lambda: [dla(10, "HIGHER", 2022, "SCOTLAND", has_transferred_to_cdp=True), dla(10, "HIGHER", 2024, "SCOTLAND"), dla(10, "HIGHER", 2025, "SCOTLAND"), dla(17, "HIGHER", 2025, "SCOTLAND"), dla(18, "HIGHER", 2025, "SCOTLAND"), dla(10, "HIGHER", 2025)])

    def hhb(**k):
        s = sim([{"age": 60, **k}], 2024, bu={"would_claim_uc": False})
        return [g(s, v, 2024) for v in ("household_benefits", "dla", "sda")]

    row("household_benefits none / dla / sda", lambda: [hhb(), hhb(dla_sc_category="HIGHER"), hhb(sda_reported=1)])

    def whp(people, y=2026, c="SCOTLAND", bu=None):
        s = sim(people, y, c, bu)
        return [g(s, v, y) for v in ("winter_heating_payment", "universal_credit", "pension_credit")]

    par = [{"age": 30}, {"age": 2}]
    row("WHP lone parent child 2, Scotland 2021..2026", lambda: [whp(par, y)[0] for y in range(2021, 2027)])
    row("WHP same, England/Wales/NI 2026", lambda: [whp(par, 2026, c)[0] for c in ("ENGLAND", "WALES", "NORTHERN_IRELAND")])
    row("WHP couple one earner child 2", lambda: whp([{"age": 30, "employment_income": 12000, "weekly_hours": 30, "employment_status": "FT_EMPLOYED"}, {"age": 30}, {"age": 2}]))
    row("WHP working lone parent child 2", lambda: whp([{"age": 30, "employment_income": 12000, "weekly_hours": 30, "employment_status": "FT_EMPLOYED"}, {"age": 2}]))
    row("WHP pension credit age 80", lambda: whp([{"age": 80}]))
    row("WHP single 30 no child; with mortgage input", lambda: [whp([{"age": 30}])[0], whp([{"age": 30}], bu={"winter_heating_payment_mortgage_interest_eligible": True})[0]])

    def sc(ages, inc, y=2024):
        ppl = [{"age": a} for a in ages]
        ppl[0]["private_pension_income"] = inc
        s = sim(ppl, y, bu={"relation_type": "COUPLE" if len(ages) == 2 else "SINGLE"})
        return [g(s, v, y) for v in ("savings_credit", "savings_credit_income", "pension_credit_income", "minimum_guarantee")]

    for ages in ((80,), (80, 78), (80, 67), (67,), (67, 67)):
        t = (189.8 if len(ages) == 1 else 301.22) * 52
        row(f"savings credit {ages} income threshold-52, threshold, +100, +1000, +1540, +2540, +9000", lambda: [sc(ages, round(t + d, 2))[0] for d in (-52, 0, 100, 1000, 1540, 2540, 9000)])
    row("  detail 80 +2540", lambda: sc((80,), 189.8 * 52 + 2540))

    def cap(c):
        s = sim([{"age": 80}], 2024, hh={"savings": c})
        return [g(s, v, 2024) for v in ("pension_credit_deemed_income", "pension_credit")]

    row("PC capital 10000,10001,10500,10501,40000,60000", lambda: [cap(c) for c in (10000, 10001, 10500, 10501, 40000, 60000)])

    def hb(claim, y=2025, ages=(70,), rep=1000):
        ppl = [{"age": a} for a in ages]
        ppl[0].update({"working_tax_credit_reported": rep, "weekly_hours": 30, "employment_income": 5000, "housing_benefit_reported": 1000})
        s = sim(ppl, y, bu={"would_claim_uc": False, "would_claim_uc_at_legacy_closure": claim, "benunit_rent": 6000}, hh={"rent": 6000, "tenure_type": "RENT_PRIVATELY"})
        return [g(s, v, y) for v in ("housing_benefit_eligible", "left_pension_route_at_legacy_closure", "housing_benefit", "universal_credit")]

    row("HB pension age on WTC, 2025: claims UC / not / 2024 claims / no WTC", lambda: [hb(True), hb(False), hb(True, 2024), hb(True, rep=0)])

    from policyengine_uk.system import system
    from policyengine_uk.utils.lha import lha_rates, northern_ireland_brmas

    def lha(path, v):
        from policyengine_uk import CountryTaxBenefitSystem
        from policyengine_uk.utils.scenario import Scenario
        out = []
        base = lha_rates(system.parameters, 2026)["rate"]
        s = sim([{"age": 30}], 2026, reform={path: {"2026": v}, path.rsplit(".", 1)[0] + ".freeze": {"2026": False}})
        new = lha_rates(s.tax_benefit_system.parameters, 2026)["rate"]
        ni = northern_ireland_brmas()
        import numpy as np
        d = np.abs(new - base) > 0.005
        return dict(ni_changed=int(d[ni].sum()), gb_changed=int(d[~ni].sum()))

    for p, v in (("gov.dwp.LHA.percentile", 0.5), ("gov.dfc.LHA.percentile", 0.5), ("gov.dwp.LHA.maximum.A", 50), ("gov.dfc.LHA.maximum.A", 50)):
        row(f"LHA {p}={v}, unfrozen", lambda: lha(p, v))
    row("NI=GB nodes", lambda: sorted(set(system.parameters.gov.dfc.LHA.children)))

    names = "wtc_entitlement would_claim_WTC is_WTC_eligible working_tax_credit_reported would_claim_uc ctc_entitlement would_claim_CTC is_CTC_eligible child_tax_credit_reported child_limit_multiple_birth_exception tax_credits_applicable_income claims_all_entitled_benefits winter_heating_payment uses_cdp household_benefits dla sda left_pension_route_at_legacy_closure pension_credit_deemed_income".split()
    row("missing variables", lambda: [n for n in names if n not in system.variables])

    import re
    import pandas as pd
    for nb in ("pension-credit", "housing-benefit"):
        d = json.loads((Path(__file__).parents[2] / f"docs/book/programs/gov/dwp/{nb}.ipynb").read_text())
        ns = {}
        for i, c in enumerate(d["cells"]):
            if c["cell_type"] != "code":
                continue
            src = "".join(c["source"])
            if not src.strip():
                continue

            def run():
                exec(compile(src, nb, "exec"), ns)
                st = [o["data"]["text/plain"] for o in c.get("outputs", []) if "data" in o and "text/html" in o["data"] and "text/plain" in o["data"]]
                txt = "".join("".join(x) for x in st)
                if "pivot_df" in src:
                    live = [float(x) for x in ns["pivot_df"].fillna(0).to_numpy().ravel()]
                    old = [float(x) for x in re.findall(r"(?<![\d-])\d+\.\d+(?![\d-])", txt)]
                    return f"ran; live {live} stored {old}"
                return "ran"

            row(f"{nb} cell {i}", run)
    pytest.fail("\n".join(x[:395] for x in T))
