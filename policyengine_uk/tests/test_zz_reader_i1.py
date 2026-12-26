import random

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

KNOWN = CountryTaxBenefitSystem().variables
NEW = ["afcs_guaranteed_income_payment", "war_pension_mobility_supplement",
       "war_widows_supplementary_pension", "maternity_allowance_weeks"]


def build(families, year, pair=False):
    """families: (region, adults, children ages). With pair, two share a home."""
    people, bus, homes = {}, {}, {}
    for f, (region, adults, kids) in enumerate(families):
        names = []
        for i, a in enumerate(adults):
            n = f"f{f}_a{i}"
            names.append(n)
            people[n] = {k: {year: v} for k, v in {
                "is_parent": bool(kids), "would_claim_carers_allowance": False,
                "income_support_reported": 4_706 if i == 0 else 0, **a}.items() if k in KNOWN}
        for i, k in enumerate(kids):
            n = f"f{f}_k{i}"
            names.append(n)
            people[n] = {"age": {year: k}}
        bus[f"b{f}"] = {"members": names, "would_claim_IS": {year: True},
                        "would_claim_uc": {year: False}, "would_claim_pc": {year: False}}
        h = f // 2 if pair else f
        homes.setdefault(f"h{h}", {"members": [], "region": {year: region}})
        homes[f"h{h}"]["members"] += names
    return Simulation(situation={"people": people, "benunits": bus, "households": homes})


def law(sim, year, adults, kids):
    """SI 1987/1967 Schs 2, 8 and 9, worked separately, no tax on these incomes."""
    par = sim.tax_benefit_system.parameters(f"{year}-06-01").gov.dwp
    couple = len(adults) == 2
    IS = par.income_support.amounts
    A = IS.amount_couples_over_18 if couple else (IS.amount_lone_over_18 if kids else IS.amount_over_25)
    g = lambda a, k: max(0, a.get(k, 0))
    disabled = any(a.get("is_disabled_for_benefits") or g(a, "sda_reported") or a.get("dla_m_category")
                   or a.get("pip_m_category") or g(a, "armed_forces_independence_payment")
                   or g(a, "incapacity_benefit_reported") or a.get("is_blind")
                   or (g(a, "war_pension_mobility_supplement")) for a in adults)
    if disabled:
        A += par.disability_premia.disability_couple if couple else par.disability_premia.disability_single
    earn = sum(g(a, "employment_income") + g(a, "self_employment_income") for a in adults)
    d = 20 if disabled or (kids and not couple) else (10 if couple else 5)
    other = sum(g(a, "private_pension_income") + g(a, "incapacity_benefit_reported") + g(a, "iidb_reported")
                + (par.sda.maximum * 52 if g(a, "sda_reported") else 0) for a in adults)
    dis = 0
    for a in adults:
        gip = g(a, "afcs_guaranteed_income_payment")
        af = g(a, "afcs_reported") - g(a, "war_pension_mobility_supplement")
        ww = g(a, "war_widows_pension_reported") - g(a, "war_widows_supplementary_pension")
        wpa = g(a, "widowed_parents_allowance_reported")
        for x in (af - gip, gip, ww, wpa):
            other += x
            dis += min(520, x)
    base = A * 52 - max(0, earn - d * 52) - other + min(1040, dis)
    ma = [(g(a, "maternity_allowance_reported"), a.get("maternity_allowance_weeks", 52)) for a in adults]
    ma = [m for m in ma if m[0]]
    if not ma:
        return max(0, base)
    m, w = ma[0]
    return max(0, base / 52) * (52 - w) + max(0, base / 52 - m / w) * w


def draw(r):
    kind = r.choice(["lone", "carer", "couple"])
    kids = [r.choice([0, 1, 3, 4])] if kind == "lone" or r.random() < 0.3 and kind == "couple" else []
    adults = []
    for i in range(2 if kind == "couple" else 1):
        a = {"age": r.choice([26, 35, 45, 58, 62])}
        if kind != "lone" and i == 0:
            a["care_hours"] = 35
        if r.random() < 0.3:
            a["employment_income"] = r.choice([0, 260, 519, 520, 521, 1_039, 1_040, 1_041, 2_600, 4_000])
        if r.random() < 0.2:
            a["self_employment_income"] = r.choice([-3_000, -1, 0, 1_200])
        if r.random() < 0.15:
            a["private_pension_income"] = r.choice([0, 500, 2_000])
        if r.random() < 0.15:
            a["is_disabled_for_benefits"] = True
        if r.random() < 0.6:
            for _ in range(r.choice([1, 1, 2])):
                b = r.choice(["iidb", "sda", "ma", "afcs", "gip", "ww", "wwsup", "mob", "wpa", "maw"])
                x = r.choice([1, 519, 520, 521, 1_040, 1_500, 2_303.6, 3_000, 5_000])
                if b == "iidb": a["iidb_reported"] = x
                if b == "sda": a["sda_reported"] = x
                if b in ("ma", "maw") and not any("maternity_allowance_reported" in q for q in adults):
                    a["maternity_allowance_reported"] = x
                    if b == "maw": a["maternity_allowance_weeks"] = r.choice([4, 13, 20, 39])
                if b in ("afcs", "gip", "mob"): a["afcs_reported"] = x
                if b == "gip": a["afcs_guaranteed_income_payment"] = x / 2
                if b == "mob" and x > 1_000: a["war_pension_mobility_supplement"] = x / 2
                if b in ("ww", "wwsup"): a["war_widows_pension_reported"] = x
                if b == "wwsup": a["war_widows_supplementary_pension"] = x / 2
                if b == "wpa" and kind == "lone": a["widowed_parents_allowance_reported"] = x
        if r.random() < 0.08:
            a["dla_m_category"] = r.choice(["LOWER", "HIGHER"])
        if r.random() < 0.05 and "sda_reported" not in a:
            a["incapacity_benefit_reported"] = 3_000
        adults.append(a)
    return (r.choice(["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]), adults, kids)


def IS(sim, year):
    return np.asarray(sim.calculate("income_support", year), float)


def test_drawn():
    lines = []
    for year in [2016, 2020, 2024, 2025]:
        r = random.Random(555 + year)
        fams = [draw(r) for _ in range(90)]
        # a partner over pension age: main's result is kept
        for f in fams[80:]:
            f[1].append({"age": 70}) if len(f[1]) == 1 and not f[2] else None
        # an input for one family reads as its default elsewhere: give all to all
        for _, adults, _k in fams:
            for a in adults:
                for k in ("afcs_guaranteed_income_payment", "war_pension_mobility_supplement", "war_widows_supplementary_pension"):
                    a.setdefault(k, 0)
        sim = build(fams, year)
        paired = IS(build(fams, year, pair=True), year)
        v = IS(sim, year)
        net = np.asarray(sim.calculate("household_net_income", year), float)
        lines.append(f"{year} IS " + " ".join(f"{x:.0f}" for x in v))
        lines.append(f"{year} NETminusIS " + " ".join(f"{x:.0f}" for x in net - v))
        lines.append(f"{year} paired-home differs: {[i for i in range(90) if abs(paired[i] - v[i]) > .5]}")
        L = [law(sim, year, a, k) for _, a, k in fams]
        lines.append(f"{year} LAW " + " ".join(f"{x:.0f}" for x in L))
        lines.append(f"{year} NAT " + " ".join(x[0][0] + ("p" if any(a["age"] >= 66 for a in x[1]) else "") for x in fams))
    out = []
    for l in lines:
        tag = " ".join(l.split(" ")[:2])
        rest = l[len(tag):]
        while rest:
            out.append(f"{tag} >{rest[:360]}")
            rest = rest[360:]
    pytest.fail("\n".join(out))


LP = dict(age=35)
CARER = dict(age=40, care_hours=35)
CA = dict(age=40, care_hours=35, would_claim_carers_allowance=True, carers_allowance_reported=4_258.8)
c = "carers_allowance"
CASES = {
    "lone parent IIDB 2303.60 + DLA mobility": ([dict(LP, iidb_reported=2303.6, dla_m_category="LOWER")], [3]),
    "lone parent IIDB 2303.60 + PIP mobility": ([dict(LP, iidb_reported=2303.6, pip_m_category="STANDARD")], [3]),
    "lone parent IIDB 2303.60 + PIP daily living": ([dict(LP, iidb_reported=2303.6, pip_dl_category="STANDARD")], [3]),
    "lone parent IIDB 2303.60 + PIP + disability entry": ([dict(LP, iidb_reported=2303.6, pip_m_category="STANDARD", is_disabled_for_benefits=True)], [3]),
    "lone parent war pension 2303.60 + PIP mobility": ([dict(LP, afcs_reported=2303.6, pip_m_category="STANDARD")], [3]),
    "lone parent AFCS 2303.60 + AFIP": ([dict(LP, afcs_reported=2303.6, armed_forces_independence_payment_reported=9_000, armed_forces_independence_payment=9_000)], [3]),
    "lone parent blind, IIDB 2303.60": ([dict(LP, iidb_reported=2303.6, is_blind=True)], [3]),
    "lone parent IIDB 1000 + incapacity benefit 3000": ([dict(LP, iidb_reported=1000, incapacity_benefit_reported=3000)], [3]),
    "carer PIP + IIDB 2303.60": ([dict(CARER, iidb_reported=2303.6, pip_m_category="STANDARD")], []),
    "couple, carer + partner PIP + IIDB 2303.60": ([dict(CARER), dict(age=40, iidb_reported=2303.6, pip_m_category="STANDARD")], []),
    "carer with CA, earns 1040, no benefit": ([dict(CA, employment_income=1040)], []),
    "carer with CA, earns 1040, AFCS 1560 (30/wk)": ([dict(CA, employment_income=1040, afcs_reported=1560)], []),
    "carer with CA, earns 1040, AFCS 1040": ([dict(CA, employment_income=1040, afcs_reported=1040)], []),
    "carer with CA, earns 1040, IIDB 230": ([dict(CA, employment_income=1040, iidb_reported=230)], []),
    "couple, carer with CA earns 1040, AFCS 1040": ([dict(CA, employment_income=1040), dict(age=40, afcs_reported=1040)], []),
    "disabled carer earns 1040, war pension 1300": ([dict(CARER, is_disabled_for_benefits=True, employment_income=1040, afcs_reported=1300)], []),
    "partner 70, SDA": ([dict(CARER, age=60, sda_reported=1), dict(age=70)], []),
    "partner 70, war pension 2444": ([dict(CARER, age=60, afcs_reported=2444), dict(age=70)], []),
    "partner 70, carer 60 earns 3000 loss -3000 IIDB 500": ([dict(CARER, age=60, employment_income=3000, self_employment_income=-3000, iidb_reported=500), dict(age=70)], []),
    "supplementary pension entered": ([dict(LP, war_widows_pension_reported=161.92 * 52, war_widows_supplementary_pension=119.23 * 52)], [3]),
    "supplementary pension not entered": ([dict(LP, war_widows_pension_reported=161.92 * 52, war_widows_supplementary_pension=0)], [3]),
    "two forces payments 520+520 entered": ([dict(LP, afcs_reported=1040, afcs_guaranteed_income_payment=520)], [3]),
    "two forces payments not entered": ([dict(LP, afcs_reported=1040, afcs_guaranteed_income_payment=0)], [3]),
    "mobility supplement entered": ([dict(LP, afcs_reported=178.55 * 52, war_pension_mobility_supplement=84.55 * 52)], [3]),
    "mobility supplement not entered": ([dict(LP, afcs_reported=178.55 * 52, war_pension_mobility_supplement=0)], [3]),
    "MA 184.03 x 20 entered": ([dict(LP, maternity_allowance_reported=3680.6, maternity_allowance_weeks=20)], [3]),
    "MA 184.03 x 20 not entered": ([dict(LP, maternity_allowance_reported=3680.6)], [3]),
    "MA 184.03 x 39 not entered": ([dict(LP, maternity_allowance_reported=184.03 * 39)], [3]),
    "wages 3000, loss -3000, IIDB 1": ([dict(LP, employment_income=3000, self_employment_income=-3000, iidb_reported=1)], [3]),
    "SDA": ([dict(LP, sda_reported=1)], [3]),
}


def test_cases():
    lines = []
    for region in ("LONDON", "NORTHERN_IRELAND"):
        for name, (adults, kids) in CASES.items():
            try:
                s = build([(region, adults, kids)], 2024)
                lines.append(f"{region[:1]} {name} | IS {IS(s, 2024)[0]:.2f} premium {s.calculate('working_age_benefits_premiums', 2024)[0]:.2f} net {s.calculate('household_net_income', 2024)[0]:.2f}")
            except Exception as e:
                lines.append(f"{region[:1]} {name} | ERROR {repr(e)[:150]}")
        if region == "NORTHERN_IRELAND":
            break
    keep = [l for l in lines if l[0] == "L"] + ["NI " + " ".join(l.split("IS ")[1].split(" ")[0] if "ERROR" not in l else "ERR" for l in lines if l[0] == "N")]
    pytest.fail("\n".join(keep))


def test_maternity_spells():
    """Each start week of a 39-week spell that overlaps the year, default entries."""
    lines = []
    for who, adults, kids, allow in [("lone parent", 1, [3], 90.5), ("couple, one a carer", 2, [], 142.25)]:
        for rate in (184.03, 140, 100, 90, 60):
            fams, laws, ws = [], [], []
            for start in range(-38, 52):
                w = min(start + 39, 52) - max(start, 0)
                a = [dict(LP, maternity_allowance_reported=rate * w)]
                if adults == 2:
                    a.append(dict(CARER))
                    a[0], a[1] = dict(a[1], income_support_reported=4706), dict(a[0])
                fams.append(("LONDON", a, kids))
                laws.append(allow * (52 - w) + max(0, allow - rate) * w)
                ws.append(w)
            v = IS(build(fams, 2024), 2024)
            L = np.array(laws)
            main = allow * 52
            far = abs(v - L) > abs(main - L) + 0.5
            exact = abs(v - L) < 0.5
            worst = int(np.argmax(np.where(far, abs(v - L) - abs(main - L), -1)))
            lines.append(f"{who} rate {rate}: spells {len(L)} exact {int(exact.sum())} nearer-than-main {int((~far & ~exact).sum())} further {int(far.sum())} | worst weeks {ws[worst]} main {main:.2f} now {v[worst]:.2f} law {L[worst]:.2f}")
    pytest.fail("\n".join(lines))
