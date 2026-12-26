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



def test_detail():
    L = []; hs = draw(24680, 540)
    extra = ["council_tax_reduction_pensioner", "council_tax_reduction_working_age_has_universal_credit", "council_tax_reduction_applicable_amount"]
    OUT.extend(extra)
    for year in (2015, 2026):
        no, fam = run(hs, year, False); yes, _ = run(hs, year, True)
        for i, (h, b, kind, la, f) in enumerate(fam):
            if la not in FOUR: continue
            d = yes["council_tax_reduction"][i] - no["council_tax_reduction"][i]; di = yes[OUT[1]][i] - no[OUT[1]][i]
            if abs(d) <= .01: continue
            if kind in ("uc", "pensioner") or d * di >= 0:
                q = {a[:9]: v for a, v in f[0].items() if a not in ("weekly_hours",)}
                L.append(f"{year} h{h} b{b} {kind} {la[:3]} {q} n{len(f)} award {no['council_tax_reduction'][i]:.2f}->{yes['council_tax_reduction'][i]:.2f} inc {no[OUT[1]][i]:.1f}->{yes[OUT[1]][i]:.1f} dis {no[OUT[3]][i]:.0f}->{yes[OUT[3]][i]:.0f} UC {no['universal_credit'][i]:.0f}->{yes['universal_credit'][i]:.0f} pens {yes[extra[0]][i]:.0f} hasuc {no[extra[1]][i]:.0f}->{yes[extra[1]][i]:.0f}")
    pytest.fail("\n" + "\n".join(L))
