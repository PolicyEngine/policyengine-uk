"""Throwaway comparison table. Not for merging."""
import hashlib, random
from collections import defaultdict
import numpy as np
import pytest
from policyengine_uk import Simulation
from policyengine_uk.utils.scenario import Scenario

FOUR = ["MERTON", "NEWHAM", "KINGSTON_UPON_THAMES", "WESTMINSTER"]
AREAS = [(a, "LONDON") for a in FOUR] * 4 + [("CAMDEN", "LONDON"), ("OXFORD", "SOUTH_EAST"), ("LEEDS", "YORKSHIRE"),
         ("CARDIFF", "WALES"), ("GLASGOW_CITY", "SCOTLAND"), ("BELFAST", "NORTHERN_IRELAND")]
KINDS = ["pay", "pay_pension", "couple_one", "couple_both", "couple_kids", "trader", "trade_loss", "smp_only",
         "esa_job", "esa_job_spp", "credits_job", "lone_parent", "two_families", "uc", "pensioner", "pay_pencontrib", "charge_couple", "zero_pay"]
OUT = ["council_tax_reduction_tax_deduction", "council_tax_reduction_applicable_income",
       "council_tax_reduction_working_age_earned_income", "council_tax_reduction_working_age_earnings_disregard",
       "council_tax_reduction", "universal_credit", "housing_benefit"]


def draw(seed, n):
    r = random.Random(seed); hs = []
    for i in range(n):
        kind = KINDS[i % len(KINDS)]; la, reg = r.choice(AREAS)
        pay = r.choice([260, 4000, 9000, 12570, 13000, 15000, 18000, 22000, round(r.uniform(5000, 30000), 2)])
        def w(age=40, pay=pay, rep=True, **k):
            d = dict(age=age, employment_income=pay, weekly_hours=20, **k)
            if rep: d["REP"] = r.choice([0, 13, 0.05 * pay, 0.1 * pay, 0.2 * pay, 0.4 * pay, 2 * pay])
            return d
        other = r.choice([0, 6000, 12000, 16000])
        f = {
            "pay": lambda: [[w()]],
            "pay_pension": lambda: [[w(private_pension_income=r.choice([3000, 8000, 14000]))]],
            "couple_one": lambda: [[w(), w(42, other, False)]],
            "couple_both": lambda: [[w(), w(42, other)]],
            "couple_kids": lambda: [[w(is_parent=True), w(42, other, False, is_parent=True), dict(age=3), dict(age=7)]],
            "trader": lambda: [[w(self_employment_income=r.choice([2000, 13000, 20000]))]],
            "trade_loss": lambda: [[w(self_employment_income=-5000)]],
            "smp_only": lambda: [[w(pay=0, statutory_maternity_pay=r.choice([2600, 6000, 9000]))]],
            "esa_job": lambda: [[w(pay=r.choice([5000, 9000, 10400, 10582, 10583, 11000, 13000]), esa_contrib_reported=7586.8, esa_includes_support_component=True) | {"weekly_hours": 12}]],
            "esa_job_spp": lambda: [[w(pay=r.choice([5000, 9000, 10400]), statutory_paternity_pay=300, esa_contrib_reported=7586.8, esa_includes_support_component=True) | {"weekly_hours": 12}]],
            "credits_job": lambda: [[w(pay=r.choice([5000, 9000, 11000]), receives_limited_capability_for_work_credits=True) | {"weekly_hours": 12}]],
            "lone_parent": lambda: [[w(is_parent=True), dict(age=5)]],
            "two_families": lambda: [[w(50)], [w(24, other)]],
            "uc": lambda: [[w()]],
            "pensioner": lambda: [[w(70, state_pension_reported=9000)]],
            "pay_pencontrib": lambda: [[w(personal_pension_contributions=2000, employee_pension_contributions=1000)]],
            "charge_couple": lambda: [[w(pay=70000, is_parent=True), w(42, 9000, False, is_parent=True), dict(age=3)]],
            "zero_pay": lambda: [[w(pay=0)]],
        }[kind]()
        if kind == "zero_pay": f[0][0]["REP"] = r.choice([0, -5.0, 100.0])
        hs.append((kind, la, reg, r.choice([1500, 2146.76, 4000]), f))
    return hs


def run(hs, year, reports, **o):
    P, B, H = {}, {}, {}; fam = []
    for h, (kind, la, reg, ct, fs) in enumerate(hs):
        mem = []
        for b, f in enumerate(fs):
            nm = []
            for k, p in enumerate(f):
                n = f"p{h}_{b}_{k}"; nm.append(n)
                q = {a: {year: v} for a, v in p.items() if a != "REP"}
                if "REP" in p and reports: q["employment_income_tax_paid"] = {year: round(p["REP"], 2)}
                P[n] = q
            B[f"b{h}_{b}"] = {"members": nm, "would_claim_uc": {year: kind == "uc"}}; mem += nm; fam.append((h, b, kind, la, f))
        H[f"h{h}"] = {"members": mem, "region": {year: reg}, "local_authority": {year: la}, "council_tax": {year: ct}}
    s = Simulation(situation=dict(people=P, benunits=B, households=H), **o)
    return {v: np.asarray(s.calculate(v, year, map_to="benunit"), float) for v in OUT}, fam


def dig(a): return hashlib.sha256((np.round(a, 1) + 0.0).astype("<f8").tobytes()).hexdigest()[:7]


def hand(f, la, year):
    """Paragraphs 52, 61, 62 and Schedule 7, for 2025 and 2026: adults under 60 with no children."""
    PA = 12570; tot = earn = 0; exempt = 0; limit = {2025: 195.5, 2026: 203.5}[year] * 52
    def it(x): return .2 * max(0, min(x, 50270) - PA) + .4 * max(0, x - 50270)
    esa = any("esa_contrib_reported" in p for p in f)
    for p in f:
        pay = p.get("employment_income", 0) + p.get("statutory_paternity_pay", 0) + p.get("statutory_maternity_pay", 0)
        oth = p.get("private_pension_income", 0) + p.get("esa_contrib_reported", 0)
        prof = max(0, p.get("self_employment_income", 0)); wp = p.get("employee_pension_contributions", 0) / 2; pp = p.get("personal_pension_contributions", 0) / 2
        ni = .08 * max(0, min(pay, 50270) - PA)
        rep = p.get("REP", -1); has = pay > 0 and rep >= 0
        both, lo, hi = it(pay + oth), it(oth), it(pay + oth) - it(pay)
        full = rep if has else both - it(oth)
        tpay = min(full, max(0, pay - ni - wp - pp)) if has else both - lo
        toth = max(min(lo, hi), min(hi, both - rep)) if has else lo
        net = prof - .2 * max(0, prof - PA) - .06 * max(0, min(prof, 50270) - PA)
        e = max(0, pay - tpay - ni - wp - pp + net); earn += e; tot += oth - toth
        cap = esa or p.get("receives_limited_capability_for_work_credits")
        if cap and 0 < e <= limit + .005 and (p.get("employment_income", 0) > 0): exempt = max(exempt, e)
    if la == "WESTMINSTER": d = 0
    else: d = max(52 * (20 if esa else 10 if len(f) == 2 else 5), exempt)
    return tot + earn - min(d, earn)


def test_table():
    L = []; hs = draw(24680, 540)
    for year in (2015, 2019, 2023, 2024, 2025, 2026, 2027, 2030):
        no, fam = run(hs, year, False); yes, _ = run(hs, year, True)
        four = np.array([x[3] in FOUR for x in fam]); ox = np.array([x[3] == "OXFORD" for x in fam])
        ucp = np.array([x[2] in ("uc", "pensioner") for x in fam])
        L.append(f"{year} none " + " ".join(dig(no[v]) for v in OUT) + " | rep others " + " ".join(dig(yes[v][~four]) for v in OUT) + " | four uc+pens " + " ".join(dig(yes[v][four & ucp]) for v in OUT))
        d = yes["council_tax_reduction"] - no["council_tax_reduction"]; di = yes[OUT[1]] - no[OUT[1]]
        g = four & ~ucp
        k = defaultdict(lambda: [0, 0, 0., 0.]); bad = 0
        for i in np.where(np.abs(d) > .01)[0]:
            if not g[i]: k[("OUT", fam[i][3])][0 if d[i] > 0 else 1] += 1; continue
            if d[i] * di[i] >= 0: bad += 1
            e = k[(fam[i][3][:3], fam[i][2])]; e[0 if d[i] > 0 else 1] += 1; e[2] = max(e[2], d[i]); e[3] = min(e[3], d[i])
        if year in (2015, 2023, 2026) or True:
            c = defaultdict(lambda: [0, 0, 0., 0.])
            for (a, b), e in k.items():
                q = c[b if a != "OUT" else "OUT" + b]; q[0] += e[0]; q[1] += e[1]; q[2] = max(q[2], e[2]); q[3] = min(q[3], e[3])
            t = " ".join(f"{a}:+{e[0]}/-{e[1]}({e[2]:.0f},{e[3]:.0f})" for a, e in sorted(c.items()))
            for z in range(0, len(t), 370): L.append("   " + t[z:z + 370])
        L.append(f"   sign mismatches {bad}; uc/hb moved {int((np.abs(yes['universal_credit']-no['universal_credit'])>.01).sum())}/{int((np.abs(yes['housing_benefit']-no['housing_benefit'])>.01).sum())}")
        if year in (2025, 2026):
            n = w = 0; ex = []
            wm = 0
            for i, (h, b, kind, la, f) in enumerate(fam):
                if la not in FOUR or kind in ("couple_kids", "lone_parent", "uc", "pensioner", "charge_couple") or b: continue
                x = hand(f, la, year); n += 1
                if abs(no[OUT[1]][i] - x) > 1: wm += 1
                if abs(yes[OUT[1]][i] - x) > 1: w += 1; ex.append((kind, la[:3], {a: v for a, v in f[0].items() if a not in ("age", "weekly_hours")}, round(yes[OUT[1]][i], 1), round(x, 1), "est", round(no[OUT[1]][i], 1)))
            L.append(f"   income by hand: with report wrong {w}/{n}; estimate differs {wm}")
            for z in ex[:6]: L.append("     " + str(z)[:380])
    pytest.fail("\n" + "\n".join(L))


def test_edges():
    L = []
    def one(la="MERTON", year=2026, sc=None, **k):
        q = dict(age=40, employment_income=17570, weekly_hours=20); q.update(k)
        s = dict(people={"a": {x: {year: v} for x, v in q.items()}}, benunits={"b": {"members": ["a"], "would_claim_uc": {year: False}}},
                 households={"h": {"members": ["a"], "region": {year: "LONDON"}, "local_authority": {year: la}, "council_tax": {year: 2146.76}}})
        o = {"scenario": Scenario(parameter_changes=sc)} if sc else {}
        sim = Simulation(situation=s, **o)
        return [round(float(sim.calculate(v, year)[0]), 2) for v in OUT[:5]]
    for la in FOUR:
        L.append(f"{la} none {one(la)} 1500 {one(la, employment_income_tax_paid=1500)} 0 {one(la, employment_income_tax_paid=0)}")
    pa = {"gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2026": 16000}}
    L.append(f"PA reform none {one(sc=pa)} 1500 {one(sc=pa, employment_income_tax_paid=1500)}")
    L.append(f"-1 {one(employment_income_tax_paid=-1)} -5 {one(employment_income_tax_paid=-5)} huge {one(employment_income_tax_paid=1e6)}")
    e = dict(weekly_hours=12, esa_contrib_reported=7586.8, esa_includes_support_component=True)
    for w, s in ((10400, 0), (10400, 300), (10100, 300), (10582, 0), (10582, 300), (10583, 0), (9800, 375), (2600, 7020), (6000, 6200), (0, 9000)):
        L.append(f"esa wages {w} smp {s}: none {one(employment_income=w, statutory_maternity_pay=s, **e)} rep0 {one(employment_income=w, statutory_maternity_pay=s, employment_income_tax_paid=0, **e)}")
    for y in (2015, 2020, 2022):
        L.append(f"{y} WES none {one('WESTMINSTER', y)} 2500 {one('WESTMINSTER', y, employment_income_tax_paid=2500)} MER {one('MERTON', y, employment_income_tax_paid=2500)}")
    pytest.fail("\n" + "\n".join(L))
