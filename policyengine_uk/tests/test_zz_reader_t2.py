"""Throwaway table for a review: not for merging."""
import datetime
import hashlib
import itertools
import random

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

SYSTEM = CountryTaxBenefitSystem()
VARIABLES = SYSTEM.variables
NEW = "domestic_rates_payable" in VARIABLES
PAY = "domestic_rates_payable" if NEW else "domestic_rates"
ON = {"gov.contrib.abolish_domestic_rates": True}
REP = {"gov.contrib.policyengine.disable_simulated_benefits": True}


def sim(year, homes, reform=None):
    """homes: dict(fams=[(people, benunit inputs)], hh=household inputs)"""
    people, bens, hhs = {}, {}, {}
    for h, home in enumerate(homes):
        hm = []
        for f, (fam, ben) in enumerate(home["fams"]):
            names = [f"p{h}_{f}_{i}" for i in range(len(fam))]
            for n, p in zip(names, fam):
                people[n] = {k: {year: v} for k, v in p.items() if k in VARIABLES}
            bens[f"b{h}_{f}"] = {"members": names, **{k: {year: v} for k, v in ben.items() if k in VARIABLES}}
            hm += names
        hhs[f"h{h}"] = {"members": hm, **{k: {year: v} for k, v in home["hh"].items() if k in VARIABLES}}
    s = {"people": people, "benunits": bens, "households": hhs}
    return Simulation(situation=s, reform=reform) if reform else Simulation(situation=s)


def calc(s, v, year):
    return np.asarray(s.calculate(v, year), float)


def ni(bill, **k):
    return dict(region="NORTHERN_IRELAND", tenure_type="OWNED_OUTRIGHT", domestic_rates=float(bill), **k)


UC = ["uc_earned_income_before_work_allowance", "uc_work_allowance", "uc_unearned_income", "uc_maximum_amount",
      "universal_credit_pre_benefit_cap", "uc_benefit_cap_reduction_after_floor"]


def relief(c, b, rates, excess=None):
    """SR 2017/184 reg 10 on the model's Universal Credit amounts of family b."""
    e, wa, un, mx, pre, cap = (c[v][b] for v in UC)
    if pre <= 0:
        return 0.0
    if excess is None:
        excess = max(max(e - wa / 2, 0) + un + pre - cap - mx, 0)
    return max(rates - 0.15 * excess, 0.0)


def net25(pay):
    return pay - max(pay - 12570, 0) * 0.2 - max(min(pay, 50270) - 12570, 0) * 0.08


# 1. Couples: every way of leaving out or entering the parent flags and the partner roles
AGES = [(20, 17), (24, 17), (30, 17), (34, 17), (19, 18), (25, 19), (36, 19), (38, 20), (36, 22), (54, 35), (55, 35), (60, 35), (40, 40), (64, 24)]
PAYS = [0, 12000, 24000, 33000, 47410]


def test_roles():
    year, L = 2025, []
    base = [(a, k, p, q) for a in AGES for k in ((), (0,), (10,)) if not (k == (10,) and a[1] < 26) for p in PAYS for q in PAYS]

    def homes(flags=(None, None), roles=(None, None)):
        out = []
        for (a, kids, p, q) in base:
            fam = [dict(age=a[0], employment_income=float(p)), dict(age=a[1], employment_income=float(q))] + [dict(age=x) for x in kids]
            for i in (0, 1):
                if flags[i] is not None and kids:
                    fam[i]["is_parent"] = flags[i]
                if roles[i] is not None:
                    fam[i]["is_claimant_or_partner"] = roles[i]
            out.append(dict(fams=[(fam, {})], hh=ni(2400)))
        return out

    s = sim(year, homes((True, True), (True, True)))
    c = {v: calc(s, v, year) for v in UC}
    law = np.array([2400 - relief(c, b, 2400.0) for b in range(len(base))])
    own = 0
    for b, (a, kids, p, q) in enumerate(base):
        # UC and the charge worked out without the model, both partners 25 or over
        if a[1] < 25 or a[0] > 65:
            continue
        mx = 12 * (628.10 + (339.0 if kids == (10,) else 292.81 if kids else 0))
        wa = 684 * 12 if kids else 0
        e = net25(p) + net25(q)
        aw = mx - 0.55 * max(e - wa, 0)
        want = 2400 - (max(2400 - 0.15 * max(max(e - wa / 2, 0) + aw - mx, 0), 0) if aw > 0 else 0)
        own += abs(want - law[b]) > 0.05
    L.append(f"homes {len(base)}; law from the model's UC differs from own sums in {own} of the homes with both 25+")
    variants = [("nothing", (None, None), (None, None)), ("elder flag", (True, None), (None, None)), ("younger flag", (None, True), (None, None)),
                ("both flags", (True, True), (None, None)), ("both flags False", (False, False), (None, None)), ("roles both", (None, None), (True, True)),
                ("roles+flags", (True, True), (True, True)), ("elder role only", (None, None), (True, None)), ("younger role only", (None, None), (None, True)),
                ("elder role, younger False", (None, None), (True, False))]
    for name, fl, ro in variants:
        got = calc(sim(year, homes(fl, ro)), PAY, year)
        d, m = np.abs(got - law), np.abs(2400 - law)
        worse = d > m + 0.02
        L.append(f"{name}: = law {int((d < 0.02).sum())}, = main {int((np.abs(got - 2400) < 0.02).sum())}, worse {int(worse.sum())}, neither {int(((d >= 0.02) & (np.abs(got - 2400) >= 0.02)).sum())}")
        if worse.any():
            pairs = {}
            for b in np.flatnonzero(worse):
                pairs.setdefault((base[b][0], base[b][1]), []).append((round(d[b] - m[b]), base[b][2:], round(float(got[b]), 2), round(float(law[b]), 2)))
            L.append("  " + "; ".join(f"{k[0]}{list(k[1])} n{len(v)} max {max(v)}" for k, v in pairs.items())[:380])
    pytest.fail("\n".join(x[:395] for x in L), pytrace=False)


# 2. Disabled workers without a finding of limited capability, 16-17 year old partners, named amounts
def test_named():
    year, L = 2025, []
    pays = [0, 6000, 9000, 12000, 16000, 20000, 24000, 28000, 33000]
    off = dict(uc_limited_capability_for_WRA=False, uc_limited_capability_for_work=False)

    def show(name, homes, *more):
        s = sim(year, homes)
        c = {v: calc(s, v, year) for v in UC}
        L.append(f"{name}: bill {[round(float(x), 2) for x in calc(s, PAY, year)]} UC {[round(float(x)) for x in calc(s, 'universal_credit', year)]}")

    for kids in ((), (10,)):
        for nm, more in (("disabled flag only", {}), ("flag, no LCW entered", off), ("no flag", None)):
            show(f"35 {kids} £2400 pays {pays} {nm}", [dict(fams=[([dict(age=35, employment_income=float(p), **({"is_disabled_for_benefits": True} if more is not None else {}), **(more or {}))] + [dict(age=k) for k in kids], {})], hh=ni(2400)) for p in pays])
    for nm, more in (("pip entered", dict(pip_dl_category="ENHANCED")), ("pip reported", dict(pip_dl_reported=5000.0))):
        try:
            show(f"35 {nm}", [dict(fams=[([dict(age=35, employment_income=float(p), **more)], {})], hh=ni(2400)) for p in pays])
        except Exception as e:
            L.append(f"{nm} {type(e).__name__} {str(e)[:100]}")
    # description
    def one(ages, bill=1200.0, ben=None, hh=None, **p0):
        return dict(fams=[([dict(age=ages[0], **p0)] + [dict(age=a) for a in ages[1:]], ben or {})], hh=ni(bill, **(hh or {})))
    n = "uc_earned_income_before_work_allowance"
    def bills(homes, v=PAY, y=year, r=None):
        return [round(float(x), 2) for x in calc(sim(y, homes, r), v, y)]
    L.append(f"three households {bills([one([75], ben=dict(would_claim_uc=False)), one([35, 10])])} {bills([one([35, 10], ben={n: 14000.0})])}")
    x = [one([35, 10], ben={n: 14000.0})]
    L.append(f"  max {bills(x, 'uc_maximum_amount')} award {bills(x, 'universal_credit')}")
    reb = dict(housing_benefit_reported=360.0, housing_benefit_report_is_rate_rebate_only=True)
    L.append(f"979.53 / 840: {bills([one([35, 10], employment_income=14000.0)])} {bills([one([35, 10], employment_income=14000.0, **reb)])}")
    L.append(f"-50: {bills([one([35], ben=dict(would_claim_uc=False), council_tax_benefit_reported=-50.0), one([35], 0.01, ben=dict(would_claim_uc=False), council_tax_benefit_reported=-50.0)])}")
    tv = dict(tv_licence=0.0, winter_fuel_allowance=0.0)
    trio = [one([80, 78], hh=tv, state_pension_reported=9000.0, **reb), one([50], hh=tv, employment_income=9000.0, **reb), one([35, 6], hh=tv, universal_credit_reported=5000.0, **reb)]
    L.append(f"8160 8160 4160 reported: {bills(trio, 'household_net_income', r=REP)}")
    L.append(f"reported benefits, none reported {bills([one([35, 6], universal_credit_reported=0.0)], r=REP)}; UC 0|5000 {bills([one([35, 6], ben=dict(universal_credit=0.0))])} {bills([one([35, 6], ben=dict(universal_credit=5000.0))])}")
    w = [one([75], employment_income=30000.0)]
    for r in (None, ON):
        L.append(f"75 on 30k {r}: tax {bills(w, 'household_tax', r=r)} net {bills(w, 'household_net_income', r=r)} IT {bills(w, 'income_tax', r=r)} NI {bills(w, 'national_insurance', r=r)} employer {bills(w, 'ni_employer', r=r)}")
    L.append(f"75 with rebate {bills([one([75], **reb)])}")
    mixed = [one([35, 10], ben=dict(universal_credit=0.0)), one([35])]
    L.append(f"mixed UC zero: bill {bills(mixed)} UC {bills(mixed, 'universal_credit')} net {bills(mixed, 'household_net_income')}; alone UC {bills([one([35])], 'universal_credit')}")
    both = lambda **k: [dict(age=35, is_claimant_or_partner=True, **k), dict(age=55, is_claimant_or_partner=True)]
    for pay in (47410.0, 52081.0):
        L.append(f"35/55 adapted 2112 pay {pay}: omitted {bills([one([35, 55], 2112.0, hh=dict(qualifies_for_domestic_rates_disabled_persons_allowance=True), employment_income=pay)])} roles {bills([dict(fams=[(both(employment_income=pay), {})], hh=ni(2112, qualifies_for_domestic_rates_disabled_persons_allowance=True))])}")
    pair = [dict(fams=[([dict(age=40, council_tax_benefit_reported=900.0)], dict(would_claim_uc=False)), ([dict(age=45, council_tax_benefit_reported=-40.0)], dict(would_claim_uc=False))], hh=ni(1200, **tv))]
    a, b = (bills(pair, "household_net_income", r=r)[0] for r in (None, ON))
    L.append(f"900/-40: {a} {b} gain {b - a:.2f}")
    gb = [dict(fams=[([dict(age=75)], {})], hh=dict(ni(x), region=g)) for g in ("LONDON", "WALES", "SCOTLAND") for x in (0, 1200, -80)]
    L.append(f"GB net rise when abolished, bills 0 1200 -80 by nation: {[round(y - x, 2) for x, y in zip(bills(gb, 'household_net_income'), bills(gb, 'household_net_income', r=ON))]}")
    pytest.fail("\n".join(x[:395] for x in L), pytrace=False)


# 3. Drawn homes in Northern Ireland, 2000 to 2031, against the law, with every fact entered and with facts left out
def draw(rng, year):
    kind = rng.choice(["pens", "pens", "pens", "uc", "uc", "uc", "uc", "vary", "two", "two", "pcouple", "disabled"])
    bill = rng.choice([-80.0, 0.0, 600.0, 1200.0, 2400.0, 3650.0, 3650.0])
    own = rng.random() < 0.6
    hh = dict(region="NORTHERN_IRELAND", domestic_rates=bill, tenure_type=rng.choice(["OWNED_OUTRIGHT", "OWNED_WITH_MORTGAGE"]) if own else rng.choice(["RENT_PRIVATELY", "RENT_FROM_COUNCIL"]))
    if not own:
        hh["rent"] = float(rng.choice([4000, 7000]))
    if rng.random() < 0.12:
        hh["qualifies_for_domestic_rates_disabled_persons_allowance"] = True
    h = dict(kind=kind, bill=bill, hh=hh, fams=[], shares=[1.0], excess=None, lpa=rng.random() < 0.88, rr=rng.random() < 0.9)

    def pens():
        born = datetime.date(year - 70, 4, 1) + datetime.timedelta(days=rng.choice([-3000, -400, 400]) if rng.random() < 0.4 else rng.randrange(365))
        mid = datetime.date(year, 10, 6)
        return [dict(age=mid.year - born.year - ((mid.month, mid.day) < (born.month, born.day)), date_of_birth=int(born.strftime("%Y%m%d")), employment_income=float(rng.choice([0, 0, 9000])))]

    def ucf():
        first = rng.choice([22, 28, 35, 45, 55])
        fam = [dict(age=first, employment_income=float(rng.choice([0, 0, 6000, 12000, 20000, 27000, 33000, 47410, 70000])))]
        if rng.random() < 0.5:
            fam.append(dict(age=max(18, first - rng.choice([0, 3, 8, 15, 17, 20, 24])), employment_income=float(rng.choice([0, 0, 8000, 26000]))))
        for p in fam:
            p["is_claimant_or_partner"] = True
        kids = rng.choice([[], [3], [10], [10, 12], [1, 5, 9]])
        for p in fam:
            p["is_parent"] = bool(kids)
        return fam + [dict(age=a, is_claimant_or_partner=False, is_parent=False) for a in kids]

    if kind == "pens":
        h["fams"].append(pens() + ([dict(age=rng.choice([9, 17]))] if rng.random() < 0.1 else []))
    elif kind == "pcouple":
        h["fams"].append(pens() + [dict(age=rng.choice([66, 75]))])
    elif kind in ("uc", "disabled"):
        h["fams"].append(ucf())
        if kind == "disabled":
            h["fams"][0][0].update(is_disabled_for_benefits=True)
            if rng.random() < 0.15:
                h["fams"][0][0].update(uc_limited_capability_for_WRA=False, uc_limited_capability_for_work=False)
    elif kind == "vary":
        kids = rng.choice([[], [10], [10, 12]])
        k = rng.choice([1, 2, 6]) if rng.random() < 0.1 else 12
        m = float(rng.choice([300, 450, 600, 700]))
        h["fams"].append([dict(age=35, employment_income=m * k, is_parent=bool(kids), is_claimant_or_partner=True)] + [dict(age=a, is_claimant_or_partner=False) for a in kids])
        h["month"] = (m, k)
    else:
        h["fams"] = [ucf(), rng.choice([ucf, pens])()]
        s = rng.choice([1.0, 0.5, 0.25, 0.0])
        h["shares"] = [s, 1 - s]
    return h


LEAVE = {"date_of_birth", "is_claimant_or_partner", "is_parent", "uc_limited_capability_for_WRA", "uc_limited_capability_for_work"}


def entry(h, full):
    fams = []
    for f, fam in enumerate(h["fams"]):
        ben = {}
        if full:
            ben = dict(would_claim_universal_credit_rate_relief=h["rr"], share_of_domestic_rates=h["shares"][f], rate_relief_assessed_excess=-1.0 if h["excess"] is None or f else h["excess"])
        ppl = [{k: v for k, v in p.items() if full or k not in LEAVE} for p in fam]
        if full:
            for p in ppl:
                p.setdefault("date_of_birth", 0)
                dis = p.get("is_disabled_for_benefits", False)
                p.setdefault("uc_limited_capability_for_WRA", dis)
                p.setdefault("uc_limited_capability_for_work", dis)
                p.setdefault("is_claimant_or_partner", p["age"] >= 18)
        fams.append((ppl, ben))
    hh = dict(h["hh"])
    if full:
        hh["would_claim_lone_pensioner_allowance"] = h["lpa"]
    return dict(fams=fams, hh=hh)


def law(h, c, b, year):
    gross = h["bill"]
    if year < 2007:
        return gross
    top = max(gross, 0.0)
    dpa = 0.25 * top if h["hh"].get("qualifies_for_domestic_rates_disabled_persons_allowance") else 0.0
    left = top - dpa
    if year >= 2018 and h["rr"]:
        for f in range(len(h["fams"])):
            if c["housing_benefit"][b + f] <= 0:
                left -= relief(c, b + f, (top - dpa) * h["shares"][f], None if h["excess"] is None or f else 12 * h["excess"])
    left = max(left, 0.0)
    if year >= 2008 and h["lpa"]:
        ppl = [p for fam in h["fams"] for p in fam if p["age"] >= 18]
        if len(ppl) == 1:
            d = ppl[0].get("date_of_birth", 0)
            share = 0.0
            if d:
                day = datetime.date(d // 10000 + 70, d // 100 % 100, 1) + datetime.timedelta(days=d % 100 - 1)
                a, z = datetime.date(year, 4, 1), datetime.date(year + 1, 4, 1)
                share = min(1.0, max(0.0, (z - day).days / (z - a).days))
            left -= 0.2 * left * share
    return left


def fam_count(homes):
    return np.cumsum([0] + [len(h["fams"]) for h in homes])


def dig(*x):
    return hashlib.sha256(b"".join(np.asarray(v, np.float64).tobytes() for v in x)).hexdigest()[:2]


@pytest.mark.parametrize("part", [0, 1, 2, 3])
def test_draw(part):
    tot, moved, bad, notes, digs, lose, stop = 0, 0, {}, [], "", 0, []
    counts = {}
    for year in list(range(2000, 2032))[part::4]:
        rng = random.Random(33640 + year)
        homes = [draw(rng, year) for _ in range(34)]
        at = fam_count(homes)
        for h in homes:
            h["excess"] = 0.0 if False else None
        try:
            s0 = sim(year, [entry(h, True) for h in homes])
            c = {v: calc(s0, v, year) if year >= 2015 else np.zeros(at[-1]) for v in UC + ["housing_benefit"]}
            for i, h in enumerate(homes):
                if h["kind"] == "vary" and year >= 2018:
                    m, k = h["month"]
                    b = at[i]
                    mx, wa = c["uc_maximum_amount"][b] / 12, c["uc_work_allowance"][b] / 12
                    if k < 12 and mx > 0:
                        aw = mx - 0.55 * max(m - wa, 0)
                        h["excess"] = max(max(m - wa / 2, 0) + aw - mx, 0) if aw > 0 else None
            for mode in (True, False):
                s = sim(year, [entry(h, mode) for h in homes])
                got = calc(s, PAY, year)
                if mode is False and year >= 2015:
                    son = sim(year, [entry(h, mode) for h in homes], ON)
                    lose += int((calc(son, "household_net_income", year) < calc(s, "household_net_income", year) - 0.011).sum())
                    outs = [calc(s, v, year) for v in ("household_net_income", "household_tax", "household_benefits", "gov_balance")]
                for i, h in enumerate(homes):
                    want, gross = law(h, c, at[i], year), h["bill"]
                    if mode is False:
                        digs += dig(got[i])[:1]
                        moved += abs(got[i] - gross) > 0.011
                        tot += 1
                        if h["kind"] in ("pens", "uc", "vary", "two", "disabled"):
                            counts[h["kind"]] = counts.get(h["kind"], 0) + 1
                    e, m = abs(got[i] - want), abs(gross - want)
                    if mode is True and e > 0.02:
                        bad["FULL"] = bad.get("FULL", 0) + 1
                        notes.append(f"FULL Y{year} {h['kind']} got {got[i]:.2f} want {want:.2f} gross {gross} {h['fams']} {h['shares']} {h['excess']}")
                    if mode is False and e > m + 0.011:
                        d = h["fams"][0][0].get("date_of_birth", 0) % 10000
                        lcw = h["fams"][0][0].get("uc_limited_capability_for_WRA") is False
                        why = "claimLPA" if h["kind"] == "pens" and not h["lpa"] else "birthday" if h["kind"] == "pens" and 1001 <= d <= 1006 else "claimRR" if not h["rr"] else "pay" if h["excess"] is not None else "noLCW" if lcw else "OTHER"
                        bad[why] = bad.get(why, 0) + 1
                        if why in ("OTHER", "noLCW"):
                            notes.append(f"{why} Y{year} {h['kind']} got {got[i]:.2f} want {want:.2f} gross {gross} {h['fams']} {h['shares']} {h['hh']['tenure_type']}")
        except Exception as e:
            stop.append(f"Y{year} {type(e).__name__} {str(e)[:120]}")
    L = [f"P{part} NI homes {tot} moved {moved} kinds {counts} further or wrong {bad} lose by abolition {lose} stops {stop}", f"P{part} D {digs}"]
    pytest.fail("\n".join(x[:395] for x in L + [n.replace("employment_income", "pay").replace("is_claimant_or_partner", "role").replace("is_parent", "par").replace("'", "") for n in notes[:7]]), pytrace=False)


# 4. Great Britain to the last digit, and years before 2001
OUT = ["household_net_income", "gov_tax", "household_tax", "pre_budget_change_household_tax", "hbai_household_net_income", "hbai_household_net_income_ahc", "household_benefits", "gov_balance", "council_tax_benefit", "universal_credit", "gov_spending"]


@pytest.mark.parametrize("half", [0, 1])
def test_gb(half):
    L = []
    for reform, nm in ((None, "none"), (REP, "reported"), (ON, "abolished, no bill"), (ON, "abolished, bill entered")):
        row = ""
        for year in list(range(2015, 2032))[half::2]:
            rng = random.Random(77 + year)
            homes = []
            for _ in range(24):
                h = draw(rng, year)
                h["hh"]["region"] = rng.choice(["LONDON", "NORTH_WEST", "WALES", "SCOTLAND", "SOUTH_EAST"])
                h["hh"]["council_tax"] = float(rng.choice([0, 1500, 2400]))
                if nm == "abolished, no bill":
                    h["hh"]["domestic_rates"] = 0.0
                h["fams"][0][0]["council_tax_benefit_reported"] = float(rng.choice([0, 0, 300, -40]))
                h["fams"][0][0]["universal_credit_reported"] = float(rng.choice([0, 3000]))
                h["fams"][0][0]["housing_benefit_reported"] = float(rng.choice([0, 0, 360]))
                homes.append(entry(h, False))
            s = sim(year, homes, reform)
            row += f"{year % 100}:" + dig(*[calc(s, v, year) for v in OUT]) + dig(calc(s, "domestic_rates", year)) + " "
        L.append(f"GB {half} {nm}: {row}")
    pytest.fail("\n".join(x[:395] for x in L), pytrace=False)


def test_early():
    L = []
    names = sorted(p.name for p in SYSTEM.parameters.get_descendants() if hasattr(p, "values_list"))
    new = [n for n in names if "local_authorities.domestic_rates" in n]
    old = [n for n in names if n not in new]
    early = [n for n in old if SYSTEM.parameters.get_child(n)("1995-01-01") is not None] if hasattr(SYSTEM.parameters, "get_child") else []
    L.append(f"parameters {len(names)} new {len(new)} rest digest {hashlib.sha256(' '.join(old).encode()).hexdigest()[:8]} with a value in 1995 {len(early)} digest without the switch {hashlib.sha256(' '.join(n for n in early if 'abolish_domestic' not in n).encode()).hexdigest()[:8]}")
    L.append(f"switch {[SYSTEM.parameters.gov.contrib.abolish_domestic_rates(f'{y}-04-06') for y in (1990, 1999, 2000, 2025)]}")
    for y in (1990, 1995, 1998, 1999, 2000, 2001, 2006, 2007):
        homes = [dict(fams=[([dict(age=35)], {})], hh=ni(1200)), dict(fams=[([dict(age=75)], {})], hh=ni(1200)), dict(fams=[([dict(age=40)], {})], hh=dict(ni(1200), region="LONDON"))]
        row = []
        for v in ("domestic_rates", PAY, "gov_tax", "household_tax", "pre_budget_change_household_tax", "hbai_household_net_income_before_reset_to_zero", "household_net_income"):
            try:
                row.append(f"{v[:12]} {[round(float(x), 2) for x in calc(sim(y, homes), v, y)]}")
            except Exception as e:
                row.append(f"{v[:12]} {type(e).__name__}")
        from policyengine_uk.variables.gov.gov_tax import GOV_TAX_VARIABLES
        try:
            s = sim(y, homes)
            for n in GOV_TAX_VARIABLES:
                if n != PAY:
                    s.set_input(n, y, np.zeros(3))
            row.append(f"gov_tax others 0 {[round(float(x), 2) for x in calc(s, 'gov_tax', y)]}")
        except Exception as e:
            row.append(f"gov_tax others 0 {type(e).__name__}")
        L.append(f"{y}: " + " | ".join(row))
    pytest.fail("\n".join(x[:395] for x in L), pytrace=False)
