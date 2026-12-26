"""Throwaway: made-up homes, for comparing two versions."""
import base64, json, sys, zlib
from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta
import multiprocessing
import numpy as np

YEARS = list(range(2015, 2031))
HOMES = 90
Q = "tax_free_childcare_eligible_declaration_periods"
CH = "forgoes_universal_credit_for_tax_free_childcare"
FAM = ["tax_free_childcare", "universal_credit", "childcare_grant", CH, "tax_free_childcare_without_universal_credit"]
RATES = dict(dla=(76.7, 30.3, 114.6), pip=(76.7, 114.6), )

def homes(year, entries, seed=71):
    r = np.random.default_rng([seed, year, entries])
    pick = lambda *x: x[int(r.integers(len(x)))]
    out = []
    for h in range(HOMES):
        region = pick("LONDON", "NORTH_EAST", "SCOTLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND")
        fams = []
        for f in range(1 + (r.random() < 0.3)):
            student = bool(r.random() < 0.2)
            claims = bool(r.random() < 0.55)
            pay = float(pick(14_000, 26_000, 34_000, 38_000, 41_000, 44_000, 47_000, 50_000, 55_000, 62_000, 75_000, 98_000)) + float(r.integers(0, 3000))
            if student: pay = float(r.integers(11_000, 22_000))
            ps = [dict(age=int(r.integers(24, 58)), employment_income=pay, hours_worked=1900, is_parent=True, is_claimant_or_partner=True)]
            if student: ps[0].update(childcare_grant_full_time_student=True, childcare_grant_student_finance_eligible=True)
            if r.random() < 0.08: ps[0].update(self_employment_income=float(-r.integers(500, 6000)))
            if r.random() < 0.1: ps[0].update(savings_interest_income=float(r.integers(100, 3000)))
            if r.random() < 0.35:
                ps.append(dict(age=int(r.integers(24, 58)), employment_income=float(r.integers(9_000, 30_000)), hours_worked=1700, is_parent=True, is_claimant_or_partner=True))
            for c in range(int(pick(1, 1, 2, 2, 3))):
                band = pick((0, 4000), (3900, 4300), (4300, 5800), (5700, 6200))
                born = date(year + 1, 4, 5) - timedelta(days=int(r.integers(*band)) + 1)
                age = year - born.year - ((born.month, born.day) > (4, 6)) 
                age = max(age, 0)
                k = dict(age=age, date_of_birth=int(born.strftime("%Y%m%d")), childcare_expenses=float(pick(0, 2_500, 6_000, 10_000, 14_000, 22_000)), is_parent=False, is_claimant_or_partner=False)
                kind = r.random(); note = "none"
                old = age >= 16
                if kind < 0.27:
                    note = "category"
                    if region == "SCOTLAND" and year >= 2023: k.update(pick(dict(cdp_care_category="MIDDLE"), dict(cdp_mobility_category="HIGHER")) if not old else dict(adp_daily_living_category="STANDARD"))
                    else: k.update(pick(dict(dla_sc_category="LOWER"), dict(dla_sc_category="MIDDLE"), dict(dla_sc_category="HIGHER", dla_m_category="HIGHER")) if not old else dict(pip_dl_category=pick("STANDARD", "ENHANCED")))
                elif kind < 0.6:
                    note = "part"
                    w = int(r.integers(1, 52)); name = pick("dla", "dla", "dla_sc", "pip", "pip_dl", "child_disability_payment")
                    k[name] = round(w * pick(30.3, 76.7, 80.0, 114.6, 60.6, 107.0, 144.9, 194.6), 2)
                    if r.random() < 0.15 and name == "dla": k["dla_sc_category"] = "HIGHER"; 
                elif kind < 0.7:
                    note = "generic"; k["is_disabled_for_benefits"] = True
                    if r.random() < 0.5: k["dla_sc_category"] = "MIDDLE"
                elif kind < 0.73:
                    note = "blind"; k["is_blind"] = True
                k["_note"] = note
                ps.append(k)
            if r.random() < 0.08: ps.append(dict(age=int(r.integers(18, 20)), employment_income=float(r.integers(0, 9000)), is_parent=False, is_claimant_or_partner=False))
            b = dict(would_claim_uc=claims)
            if r.random() < 0.05: b["would_claim_tfc"] = False
            if student and r.random() < 0.75: b.update(WTC_childcare_element=0.0); b.update(dict(would_claim_uc_childcare=False) if claims else dict(uc_childcare_element=0.0))
            if entries: b[Q] = int(pick(1, 1, 2, 2, 3, 3, 4, 0))
            fams.append((ps, b))
        if r.random() < 0.06: fams.append(([dict(age=71, state_pension_reported=9000.0, is_parent=False, is_claimant_or_partner=True)], dict(would_claim_uc=False, **({Q: 0} if entries else {}))))
        out.append((region, float(r.integers(0, 14_000)) if r.random() < 0.4 else 0.0, fams))
    return out

def situation(year, hs, force=None):
    P, B, H = {}, {}, {}
    for h, (region, rent, fams) in enumerate(hs):
        mem = []
        for f, (ps, b) in enumerate(fams):
            ns = [f"p{h}_{f}_{i}" for i in range(len(ps))]
            for n, x in zip(ns, ps): P[n] = {k: {year: v} for k, v in x.items() if k[0] != "_"}
            b = dict(b)
            if force is not None: b[CH] = bool(force[min(f, 1)])
            B[f"b{h}_{f}"] = dict(members=ns, **{k: {year: v} for k, v in b.items()})
            mem += ns
        H[f"h{h}"] = dict(members=mem, region={year: region}, rent={year: rent}, tenure_type={year: "RENT_PRIVATELY" if rent else "OWNED_OUTRIGHT"})
    return dict(people=P, benunits=B, households=H)

def job(a):
    year, entries, force, seed = a
    from policyengine_uk import Simulation
    s = Simulation(situation=situation(year, homes(year, entries, seed), force))
    d = {v: np.asarray(s.calculate(v, year, map_to="benunit"), dtype=np.float32) for v in FAM}
    d["net"] = np.asarray(s.calculate("household_net_income", year), dtype=np.float32)
    d["tfc_person"] = np.asarray(s.calculate("tax_free_childcare", year), dtype=np.float32)
    return a, d

def frozen_job(a):
    import importlib.util, pathlib
    sp = importlib.util.spec_from_file_location("d", pathlib.Path(__file__).with_name("test_tax_free_childcare_dates.py")); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    return ("frozen", *a), {"x": m.drawn_families(*a).astype(np.float32)}

def test_dump():
    import pytest, os
    full = os.path.exists(__file__.replace("test_zz_dump.py", "ZZFULL"))
    seed = 71
    jobs = [(y, e, None, seed) for y in YEARS for e in (0, 1)]
    if full: jobs += [(y, e, f, seed) for y in YEARS for e in (0, 1) for f in ((0, 0), (0, 1), (1, 0), (1, 1))]
    fz = [(y, n) for y in (2017, 2022, 2023, 2026) for n in (1, 2, 3)]
    res = {}
    with ProcessPoolExecutor(4, mp_context=multiprocessing.get_context("spawn")) as ex:
        fs = [ex.submit(job, j) for j in jobs] + [ex.submit(frozen_job, j) for j in fz]
        for f in fs:
            k, d = f.result()
            res[repr(k)] = {n: base64.b64encode(v.tobytes()).decode() for n, v in d.items()}
    z = base64.b64encode(zlib.compress(json.dumps(res).encode(), 9)).decode()
    n = 9000
    pytest.fail("\n".join(f"ZZ{i:03d}:{z[j:j+n]}" for i, j in enumerate(range(0, len(z), n))) + f"\nZZEND {len(z)}", pytrace=False)
