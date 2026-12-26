import hashlib
import random

import numpy as np
import pytest

from policyengine_uk import Simulation

ABOL = "gov.contrib.abolish_domestic_rates"
REP = "gov.contrib.policyengine.disable_simulated_benefits"
BASIC = "gov.hmrc.income_tax.rates.uk[0].rate"
FLAG = "housing_benefit_report_is_rate_rebate_only"
NI = "NORTHERN_IRELAND"


def drawn(year, n=40, new=False):
    r = random.Random(557000 + year)
    P, B, H = {}, {}, {}
    for i in range(n):
        region = r.choice([NI, NI, NI, NI, "LONDON", "WALES", "SCOTLAND"])
        hm = []
        nf = r.choice([1, 1, 1, 2, 3])
        shares = {1: [1.0], 2: r.choice([[0.5, 0.5], [1.0, 0.0], [0.3, 0.7]]), 3: [0.4, 0.4, 0.2]}[nf]
        for f in range(nf):
            mem = []
            ads = r.choice([1, 1, 2])
            old = r.random() < 0.4
            for a in range(ads):
                k = f"p{i}_{f}_{a}"
                mem.append(k)
                rep = r.choice([0, 0, 0, 360, 1100])
                P[k] = dict(
                    age=r.choice([66, 69, 70, 71, 85]) if old else r.choice([18, 24, 25, 40, 60]),
                    employment_income=r.choice([0, 0, 0, 4000, 8208, 14000, 23000, 52000]),
                    self_employment_income=r.choice([0, 0, 0, 0, -4000, 6000]),
                    private_pension_income=r.choice([0, 0, 9000]) if old else 0,
                    state_pension_reported=r.choice([0, 9000, 11973]) if old else 0,
                    savings_interest_income=r.choice([0, 0, 0, 700]),
                    council_tax_benefit_reported=r.choice([0, 0, 0, 250, 900, 400, 2000]),
                    housing_benefit_reported=rep,
                )
                P[k][FLAG] = rep > 0 and r.random() < 0.6
            for c in range(0 if old else r.choice([0, 0, 1, 2, 3])):
                k = f"c{i}_{f}_{c}"
                mem.append(k)
                P[k] = {**{q: 0 for q in P[mem[0]]}, FLAG: False, "age": r.choice([0, 4, 11, 17])}
            B[f"b{i}_{f}"] = {"members": mem, "would_claim_uc": {year: r.random() < 0.75}}
            if new:
                B[f"b{i}_{f}"]["share_of_domestic_rates"] = {year: shares[f]}
            hm += mem
        H[f"h{i}"] = {
            "members": hm,
            "region": {year: region},
            "tenure_type": {year: r.choice(["RENT_PRIVATELY", "OWNED_OUTRIGHT", "RENT_FROM_HA"])},
            "domestic_rates": {year: r.choice([-80, 0, 0.01, 640, 1200, 1200, 2750])},
            "tv_licence": {year: 0},
        }
        H[f"h{i}"]["rent"] = {year: 5200 if H[f"h{i}"]["tenure_type"][year].startswith("RENT") else 0}
        ad = r.random() < 0.15
        if new:
            H[f"h{i}"]["qualifies_for_domestic_rates_disabled_persons_allowance"] = {year: ad}
    return {"people": {k: {q: {year: v} for q, v in d.items()} for k, d in P.items()}, "benunits": B, "households": H}


NET = ["household_net_income", "hbai_household_net_income_before_reset_to_zero"]
TAX = ["gov_tax", "household_tax", "pre_budget_change_household_tax"]


def has(s):
    return "domestic_rates_payable" in s.tax_benefit_system.variables


def md(x):
    return hashlib.md5((np.round(np.asarray(x, float), 0) + 0.0).tobytes()).hexdigest()[:5]


def cell(year, reform, new=False):
    s = Simulation(situation=drawn(year, new=new), reform=reform) if reform else Simulation(situation=drawn(year, new=new))
    c = lambda v: np.asarray(s.calculate(v, year), float)
    abol = bool(reform and ABOL in reform)
    gross = c("domestic_rates")
    if has(s):
        bill = c("domestic_rates_payable")
        wd = np.asarray(s.calculate("domestic_rates_support_removed", year, map_to="household"), float)
    else:
        bill, wd = (0 * gross if abol else gross), 0 * gross
    k = [c(v) + bill + wd for v in NET] + [c(v) - bill for v in TAX]
    k += [c("household_benefits") + wd, c("gov_spending") + wd]
    return s, bill, wd, md(np.concatenate(k)), gross


def mine(s, year, abol=False):
    """The bill written out home by home from the regulations."""
    c = lambda v, **k: np.asarray(s.calculate(v, year, **k))
    P, B, H = (s.populations[x] for x in ("person", "benunit", "household"))
    fam_of, home_of = P.benunit.members_entity_id, P.household.members_entity_id
    age, dis = c("age"), np.asarray(c("is_child_benefit_payable_for_person"), bool)
    claims_cb = np.asarray(c("would_claim_child_benefit"), bool)
    reb, flag = c("housing_benefit_reported"), np.asarray(c(FLAG), bool)
    rep = c("council_tax_benefit_reported")
    uc, earn, wa = c("universal_credit_pre_benefit_cap"), c("uc_earned_income_before_work_allowance"), c("uc_work_allowance")
    un, cap, mx = c("uc_unearned_income"), c("uc_benefit_cap_reduction_after_floor"), c("uc_maximum_amount")
    hb, share = c("housing_benefit"), c("share_of_domestic_rates")
    gross, ni = c("domestic_rates"), c("region") == NI
    ad = np.asarray(c("qualifies_for_domestic_rates_disabled_persons_allowance"), bool)
    out, wd = [], []
    for h in range(H.count):
        who = np.where(home_of == h)[0]
        bill = max(gross[h], 0)
        if not ni[h]:
            out.append(bill), wd.append(0)
            continue
        dpa = 0.25 * bill * ad[h]
        relief = support = rebate = 0
        for f in sorted(set(fam_of[who])):
            m = who[fam_of[who] == f]
            r = max(rep[m].sum(), 0)
            b = sum(max(reb[j], 0) for j in m if flag[j])
            support += r
            rebate += b
            if year >= 2018 and uc[f] > 0 and hb[f] <= 0 and b <= 0:
                inc = max(earn[f] - 0.5 * wa[f], 0) + un[f] + uc[f] - cap[f]
                rr = max((bill - dpa) * share[f] - 0.15 * max(inc - mx[f], 0), 0)
                relief += max(rr - r, 0)
        ig = [age[j] < 18 or (dis[j] and claims_cb[fam_of[j]]) for j in who]
        alone = any(age[j] >= 70 and all(ig[y] for y in range(len(who)) if y != x) for x, j in enumerate(who))
        left = max(bill - dpa - rebate - relief - support, 0)
        cut = dpa + rebate + relief + 0.2 * left * alone
        out.append(bill - min(cut, max(bill - support, 0)))
        wd.append(min(support, bill) if abol else 0)
    return np.array(out), np.array(wd)


def test_abolition_identity():
    """On minus off, home by home, on the same commit."""
    out, n = [], 0
    names = NET + TAX + ["household_benefits", "gov_spending", "gov_balance"]
    for y in (2016, 2018, 2021, 2024, 2025, 2026, 2027, 2029, 2030):
        for new in (True,):
            a = Simulation(situation=drawn(y, new=new))
            b = Simulation(situation=drawn(y, new=new), reform={ABOL: {str(y): True}})
            c = lambda s, v: np.asarray(s.calculate(v, y), float)
            ni = np.asarray(a.calculate("region", y)) == NI
            pay = np.where(ni, c(a, "domestic_rates_payable"), 0)
            wd = np.asarray(b.calculate("domestic_rates_support_removed", y, map_to="household"), float)
            want = {**{v: pay - wd for v in NET}, **{v: -pay for v in TAX}, "household_benefits": -wd, "gov_spending": -wd, "gov_balance": wd - pay}
            n += len(pay)
            for v in names:
                d = c(b, v) - c(a, v)
                for i in np.where(abs(d - want[v]) > 0.05)[0]:
                    ct = lambda s: np.round(np.asarray(s.calculate("council_tax_benefit", y))[s.populations["benunit"].household("household_id", y) == i], 2) if False else round(float(np.asarray(s.calculate("council_tax_benefit", y, map_to="household"))[i]), 2)
                    if len(out) < 30:
                        out.append(f"@A {y} new={new} h{i} {v} moved {d[i]:.2f} due {want[v][i]:.2f} gross {c(a,'domestic_rates')[i]:.2f} wd {wd[i]:.2f} ctb {ct(a)}->{ct(b)}")
            lost = np.where(c(b, NET[0]) - c(a, NET[0]) < -0.02)[0]
            if len(lost):
                out.append(f"@A {y} new={new} LOSE {list(lost)}")
    pytest.fail(f"\n@A homes {n} bad lines {len(out)}\n" + "\n".join(out))


def test_against_mine():
    out, n, bad = [], 0, 0
    for y in range(2015, 2031):
        for abol in (False, True):
            s = Simulation(situation=drawn(y, new=True), reform={ABOL: {str(y): True}} if abol else {BASIC: 0.2})
            m, w = mine(s, y, abol)
            a = np.asarray(s.calculate("domestic_rates_less_reliefs", y), float)
            b = np.asarray(s.calculate("domestic_rates_support_removed", y, map_to="household"), float)
            n += len(a)
            for i in np.where((abs(a - m) > 0.05) | (abs(b - w) > 0.05))[0]:
                bad += 1
                if len(out) < 12:
                    out.append(f"@M {y} abol={abol} h{i} model {a[i]:.2f} mine {m[i]:.2f} removed {b[i]:.2f}/{w[i]:.2f}")
    pytest.fail(f"\n@M homes {n} differ {bad}\n" + "\n".join(out))


def home(fams, bill=1200, region=NI, year=2025, hh=None, **bu):
    P, B, m = {}, {}, []
    keys = {k for f in fams for p in f for k in p}
    for i, f in enumerate(fams):
        names = []
        for j, p in enumerate(f):
            P[f"p{i}{j}"] = {k: {year: p.get(k, False if k == FLAG else 0)} for k in keys}
            names.append(f"p{i}{j}")
        B[f"b{i}"] = {"members": names, **{k: {year: v[i] if isinstance(v, list) else v} for k, v in bu.items()}}
        m += names
    h = {"members": m, "region": region, "domestic_rates": bill, "tv_licence": 0, "winter_fuel_allowance": 0, **(hh or {})}
    return {"people": P, "benunits": B, "households": {"h": {k: (v if k == "members" else {year: v}) for k, v in h.items()}}}


def show(sit, reform=None, year=2025):
    s = Simulation(situation=sit, reform=reform) if reform else Simulation(situation=sit)
    c = lambda v: round(float(np.asarray(s.calculate(v, year)).sum()), 2)
    b = c("domestic_rates_payable") if has(s) else c("domestic_rates")
    return dict(bill=b, net=c("household_net_income"), ben=c("household_benefits"), hb=c("housing_benefit"), ctb=c("council_tax_benefit"), uc=c("universal_credit"), bal=c("gov_balance"))


HB = "housing_benefit_reported"
CT = "council_tax_benefit_reported"
OWN = {"tenure_type": "OWNED_OUTRIGHT"}
RENT = {"tenure_type": "RENT_PRIVATELY", "rent": 5200}
E = "employment_income"
old = dict(age=75, state_pension_reported=9000)
young = dict(age=35)
kid = dict(age=6)
N = {
    "rebate 360 + HB entered 360": lambda: show(home([[{**old, HB: 360, FLAG: True}]], hh=OWN, housing_benefit=360.0)),
    "couple 80/78 rebate 360, reported option": lambda: show(home([[{**old, HB: 360, FLAG: True}, dict(age=78)]], hh=OWN), {REP: True}),
    "couple 80/78 no rebate, reported option": lambda: show(home([[old, dict(age=78)]], hh=OWN), {REP: True}),
    "age 50 rebate 360": lambda: show(home([[dict(age=50, **{HB: 360, FLAG: True, E: 9000})]], hh=OWN)),
    "age 50 rebate 360, reported option": lambda: show(home([[dict(age=50, **{HB: 360, FLAG: True, E: 9000})]], hh=OWN), {REP: True}),
    "age 50 no rebate, reported option": lambda: show(home([[dict(age=50, **{HB: 0, FLAG: False, E: 9000})]], hh=OWN), {REP: True}),
    "75 reports 700, reported option + abolish": lambda: show(home([[{**old, CT: 700}]], hh=OWN), {REP: True, ABOL: True}),
    "age 50 rebate 360, reported option + abolish": lambda: show(home([[dict(age=50, **{HB: 360, FLAG: True, E: 9000})]], hh=OWN), {REP: True, ABOL: True}),
    "NI couple 80/78 rebate 360": lambda: show(home([[{**old, HB: 360, FLAG: True}, dict(age=78)]], hh=OWN)),
    "UC parent flagged rebate, reported option": lambda: show(home([[{**young, HB: 360, FLAG: True, "universal_credit_reported": 5000}, kid]], hh=OWN, would_claim_uc=True), {REP: True}),
    "London couple bill -80": lambda: show(home([[dict(age=40, **{E: 30000})]], hh=OWN, region="LONDON", bill=-80)),
    "two pensioners' families, one reports -40, other 900, abolish": lambda: show(home([[{**old, CT: 900}], [{**old, CT: -40}]], hh=OWN), {ABOL: True}),
    "two pensioners' families, one reports -40, other 900": lambda: show(home([[{**old, CT: 900}], [{**old, CT: -40}]], hh=OWN)),
    "UC self-employed 5000": lambda: show(home([[dict(age=35, self_employment_income=5000), kid]], hh=OWN, would_claim_uc=True)),
    "UC parent with flagged rebate 360": lambda: show(home([[{**young, HB: 360, FLAG: True}, kid]], hh=OWN, would_claim_uc=True)),
    "UC parent with pension 3000": lambda: show(home([[dict(age=60, private_pension_income=3000)]], hh=OWN, would_claim_uc=True)),
    "75 alone, no claim": lambda: show(home([[old]], hh={**OWN, "would_claim_lone_pensioner_allowance": False})),
    "75 + live-in lone UC adult 40": lambda: show(home([[old], [dict(age=40)]], hh=OWN, would_claim_uc=[False, True])),
    "2027 UC couple 30k": lambda: show(home([[dict(age=35, **{E: 30000}), dict(age=33), kid, dict(age=3)]], hh=OWN, year=2027, would_claim_uc=True), year=2027),
}


def test_named():
    out = []
    for k, f in N.items():
        try:
            r = " ".join(f"{a}={b}" for a, b in f().items())
        except Exception as e:
            r = f"{type(e).__name__}: {str(e)[:150]}"
        out.append(f"@N {k} => {r}")
    pytest.fail("\n" + "\n".join(out))
