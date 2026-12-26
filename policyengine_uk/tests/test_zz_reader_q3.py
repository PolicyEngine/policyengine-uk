"""Throwaway comparison, not for merging."""
import zlib

import numpy as np
import pytest

from policyengine_uk import Simulation

L = ["MERTON", "NEWHAM", "KINGSTON_UPON_THAMES"]
W, WRA, S = "uc_limited_capability_for_work", "uc_limited_capability_for_WRA", "esa_includes_support_component"


def build(year, homes, reform=None):
    """homes: (region, area, bill, [ [ (person dict) ... ] ... ], named extra benunit inputs)"""
    P, B, H = {}, {}, {}
    for i, (region, area, bill, units) in enumerate(homes):
        al = []
        for u, (m, ben) in enumerate(units):
            ns = [f"p{i}_{u}_{j}" for j in range(len(m))]
            for n, x in zip(ns, m):
                P[n] = {k: {year: v} for k, v in x.items()}
            B[f"b{i}_{u}"] = {"members": ns, **{k: {year: v} for k, v in {"would_claim_uc": False, "would_claim_council_tax_reduction": True, **ben}.items()}}
            al += ns
        H[f"h{i}"] = {"members": al, "region": {year: region}, "council_tax": {year: bill}}
        if area:
            H[f"h{i}"]["local_authority"] = {year: area}
    return Simulation(situation={"people": P, "benunits": B, "households": H}, reform=reform)


def get(s, n, y):
    return np.asarray(s.calculate(n, y), dtype=np.float64)


AMT = {  # single 25+, single <25, couple, DP s/c, EDP s/c, SDP s/2x, WRAC, SC
    2025: (92.05, 72.90, 144.65, 43.20, 61.65, 21.20, 30.25, 82.90, 36.55, 48.50),
    2026: (95.55, 75.65, 150.15, 44.85, 64.00, 22.00, 31.40, 86.05, 37.95, 50.35),
}


def comp(p, use_typed):
    """0 none, 1 work, 2 support. The person's own answers only."""
    esa = p.get("esa_contrib", 0) > 0
    conv = p.get("has_converted_esa_award", False)
    if p.get(WRA):
        g = 2
    elif S in p:
        g = 2 if (p[S] and (esa or conv)) else 1 if (p.get(W) or conv) else 0
    elif p.get(W):
        g = 1
    elif esa or conv:
        g = 2
    else:
        g = 0
    claim = esa or conv or p.get("had_main_phase_esa_claim", False)
    return g, claim


def lawful(year, m, kingston):
    a = AMT[year]
    pip = [("pip_dl_category" in p) for p in m]
    app = next((i for i, p in enumerate(m) if p.get("is_council_tax_reduction_applicant")), max(range(len(m)), key=lambda i: (m[i]["age"], -i)))
    couple = len(m) == 2
    g = [comp(p, True) for p in m]
    dp = any(pip) and g[app][0] == 0
    edp = (any(pip) and not kingston) or g[app][0] == 2
    sdp = all(pip)
    c = 0
    if not dp:
        order = [app] + [i for i in range(len(m)) if i != app]
        for i in order:
            if g[i][0] and g[i][1]:
                c = a[8] if g[i][0] == 1 else a[9]
                break
    old = max(p["age"] for p in m) >= 25
    pa = a[2] if couple else a[0] if (old or c) else a[1]
    tot = pa + dp * (a[4] if couple else a[3]) + edp * (a[6] if couple else a[5]) + sdp * a[7] * (2 if couple else 1) + c
    return 52 * tot


def draw(rng, mode, named):
    m = []
    for j in range(1 + int(rng.random() < 0.6)):
        p = {"age": int(rng.choice([19, 23, 25, 40, 45, 62]) if not m else max(18, min(64, m[0]["age"] + rng.choice([-9, -1, 0, 1, 9]))))}
        if rng.random() < 0.45:
            p["employment_income"] = float(rng.choice([4000, 8000, 9500, 12000, 14000, 20000]))
            p["weekly_hours"] = float(rng.choice([10, 15, 16, 20, 30]))
        if rng.random() < 0.3:
            p["private_pension_income"] = float(rng.choice([2000, 6000, 9000]))
        if rng.random() < 0.55:
            p["esa_contrib"] = 4000.0
        elif rng.random() < 0.3:
            p["had_main_phase_esa_claim"] = True
        if rng.random() < 0.05:
            p["has_converted_esa_award"] = True
        if rng.random() < 0.25:
            p["pip_dl_category"] = "STANDARD"
            p["is_disabled_for_benefits"] = True
        if mode != "none" and rng.random() < 0.4:
            p[W] = bool(rng.random() < 0.5)
        if mode != "none" and rng.random() < 0.3:
            p[WRA] = bool(rng.random() < 0.4)
        m.append(p)
    if mode == "typed":  # everybody has an explicit group
        for p in m:
            p[S] = bool(p.get("esa_contrib", 0) > 0 and rng.random() < 0.6)
    if mode == "one typed":  # a few people have one
        for p in m:
            if p.get("esa_contrib") and rng.random() < 0.15:
                p[S] = False
    if named and rng.random() < 0.6:
        m[int(rng.integers(0, len(m)))]["is_council_tax_reduction_applicant"] = True
    return m


def law_table(lines):
    for year in (2025, 2026):
        for mode in ("none", "answers", "typed", "one typed"):
            rng = np.random.default_rng(year + len(mode))
            homes = [("LONDON", L[i % 3], float(rng.choice([1000, 1500, 3000])), [(draw(rng, mode, True), {})]) for i in range(240)]
            s = build(year, homes)
            aa = get(s, "council_tax_reduction_applicable_amount", year)
            aw = get(s, "simulated_council_tax_reduction_benunit", year)
            exp = np.array([lawful(year, h[3][0][0], h[1] == L[2]) for h in homes])
            bad = np.abs(aa - exp) > 0.02
            lines.append(f"LAW {year} {mode}: homes={len(homes)} wrong={bad.sum()} low={(aa<exp-0.02).sum()} awards={aw.sum():.2f}")
            for i in np.where(bad)[0][:12]:
                lines.append(f"  {homes[i][1][:4]} {homes[i][3][0][0]} model {aa[i]/52:.2f} law {exp[i]/52:.2f}")


def show(lines, label, area, m, year=2026, other=None, bill=1500.0, ben=None):
    homes = [("LONDON", area, bill, [(m, ben or {})])]
    if other:
        homes.append(("LONDON", "CAMDEN", 1500.0, [(other, {})]))
    s = build(year, homes)
    lines.append(f"H {label} | {area[:4]} {year}: award {get(s, 'simulated_council_tax_reduction_benunit', year)[0]:.2f} aa/wk {get(s, 'council_tax_reduction_applicable_amount', year)[0]/52:.2f} disr/wk {get(s, 'council_tax_reduction_working_age_earnings_disregard', year)[0]/52:.2f} comp {np.round(get(s, 'council_tax_reduction_esa_component', year)/52, 2).tolist() if 'council_tax_reduction_esa_component' in s.tax_benefit_system.variables else '-'}")


def homes_table(lines):
    worker = dict(age=45, employment_income=12000, weekly_hours=20)
    esa = dict(age=45, esa_contrib=4000)
    single = dict(age=40, private_pension_income=8000, esa_contrib=4000)
    for a in L:
        show(lines, "couple no answers", a, [worker, esa])
        show(lines, "worker W False", a, [{**worker, W: False}, esa])
        show(lines, "worker W True", a, [{**worker, W: True}, esa])
        show(lines, "worker S False", a, [{**worker, S: False}, esa])
        show(lines, "ESA named applicant", a, [worker, {**esa, "is_council_tax_reduction_applicant": True}])
        show(lines, "both ESA, one in assessment (S False)", a, [{**esa, S: False}, {**esa, "employment_income": 12000, "weekly_hours": 20}])
        show(lines, "both ESA, one in assessment, other typed True", a, [{**esa, S: False}, {**esa, S: True, "employment_income": 12000, "weekly_hours": 20}])
        show(lines, "single", a, [single])
        show(lines, "single, Camden S False", a, [single], other=[dict(age=40, esa_contrib=4000, **{S: False})])
        show(lines, "single, Camden W True", a, [single], other=[dict(age=40, esa_contrib=4000, **{W: True})])
        show(lines, "single S False", a, [{**single, S: False}])
        show(lines, "single W True", a, [{**single, W: True}])
        show(lines, "age 22 ESA", a, [{**single, "age": 22}])
        show(lines, "lone parent ESA works 16", a, [dict(age=35, esa_contrib=4000, employment_income=9000, weekly_hours=16), dict(age=6)], bill=3000.0)
        show(lines, "carer partner", a, [{**esa}, dict(age=45, carers_allowance_reported=1000, employment_income=9000, weekly_hours=20)], bill=3000.0)


def pool(year, seed):
    rng = np.random.default_rng(seed)
    regs = [("LONDON", x) for x in L] * 2 + [("LONDON", "CAMDEN"), ("NORTH_WEST", None), ("SCOTLAND", None), ("SCOTLAND", None), ("WALES", None), ("WALES", None), ("NORTHERN_IRELAND", None)]
    out = []
    for i in range(150):
        reg, area = regs[int(rng.integers(0, len(regs)))]
        us = []
        for u in range(1 + int(rng.random() < 0.25)):
            m = draw(rng, "none" if i % 2 else "answers", False) if True else None
            for p in m:
                p.pop("had_main_phase_esa_claim", None)
                p.pop("has_converted_esa_award", None)
                if rng.random() < 0.15:
                    p["self_employment_income"] = round(float(rng.normal(1000, 5000)), 2)
                if rng.random() < 0.1:
                    p["savings_interest_income"] = float(rng.choice([5, 300, 1200]))
                if rng.random() < 0.1:
                    p["age"] = int(rng.choice([18, 66, 70]))
            m += [{"age": int(rng.integers(0, 16)), **({"childcare_expenses": float(rng.uniform(500, 9000))} if rng.random() < 0.3 else {})} for _ in range(int(rng.choice([0, 0, 0, 1, 2])))]
            us.append((m, {"would_claim_uc": bool(rng.random() < 0.25)}))
        out.append((reg, area, float(rng.choice([800, 1500, 2500])), us))
    return out


def broad(lines):
    for year in range(2015, 2031):
        hs = pool(year, year * 13)
        s = build(year, hs)
        inside = np.array([h[1] in L for h in hs for _ in h[3]])
        aw = get(s, "simulated_council_tax_reduction_benunit", year)
        aa = get(s, "council_tax_reduction_applicable_amount", year)
        d = get(s, "council_tax_reduction_working_age_earnings_disregard", year)
        net = get(s, "household_net_income", year)
        hin = np.array([h[1] in L for h in hs])
        c = lambda m: zlib.crc32(np.round(np.r_[aw[m], aa[m], d[m]], 2).tobytes())
        lines.append(f"B {year} out={(~inside).sum()} crcout={c(~inside)} net={zlib.crc32(np.round(net[~hin], 2).tobytes())} paid={(aw[~inside]>0).sum()} in={inside.sum()} crcin={c(inside)}")
        if year >= 2023:
            v = "".join(f"{x:.0f}/{y/52:.1f}/{z/52:.1f}," for x, y, z in zip(aw[inside], aa[inside], d[inside]))
            lines += [f"V{year} {v[k:k+370]}" for k in range(0, len(v), 370)]


def extra(lines):
    y = 2026
    m = [dict(age=40, private_pension_income=8000, esa_contrib=4000)]
    h = [("LONDON", "MERTON", 1500.0, [(m, {})])]
    s = build(y, h)
    c = s.clone()
    lines.append(f"X clone {get(c, 'simulated_council_tax_reduction_benunit', y)[0]:.2f} base {get(s, 'simulated_council_tax_reduction_benunit', y)[0]:.2f}")
    try:
        r = build(y, h, {"gov.local_authorities.merton.council_tax_reduction.working_age.esa_component.support": {"2026": 0}})
        lines.append(f"X support 0: {get(r, 'simulated_council_tax_reduction_benunit', y)[0]:.2f}")
    except Exception as e:
        lines.append(f"X reform {type(e).__name__}")
    s = build(2025, [("LONDON", "MERTON", 1500.0, [(m, {})])])
    for yy in (2025, 2026, 2027):
        lines.append(f"X carry {yy}: {get(s, 'simulated_council_tax_reduction_benunit', yy)[0]:.2f}")


def test_table():
    lines = []
    single = dict(age=40, private_pension_income=8000, esa_contrib=4000)
    sick = dict(age=45, private_pension_income=6000, esa_contrib=4000, is_disabled_for_benefits=True)
    homes = {
        "single": [single],
        "single, work group": [{**single, W: True}],
        "disabled single, work group": [{**sick, "private_pension_income": 9000, W: True}],
        "couple, worker": [dict(age=45, employment_income=12000, weekly_hours=20), dict(age=45, esa_contrib=4000)],
        "applicant ESA, disabled partner PIP": [dict(age=45, esa_contrib=4000), dict(age=45, employment_income=14000, weekly_hours=30, is_disabled_for_benefits=True, pip_dl_category="STANDARD")],
    }
    from policyengine_uk import CountryTaxBenefitSystem
    params = CountryTaxBenefitSystem().parameters
    for y in range(2025, 2031):
        q = params(f"{y}-06-01").gov
        c = getattr(q.local_authorities.merton.council_tax_reduction.working_age, "esa_component", None)
        lines.append(f"P {y} dp couple {q.dwp.disability_premia.disability_couple:.2f} single 25+ {q.dwp.housing_benefit.allowances.single.older:.2f} comp {(round(c.work_related_activity, 2), round(c.support, 2)) if c else None}")
        for n, m in homes.items():
            show(lines, n, "MERTON", m, y)
    print("\n".join("ZZ " + x for x in lines))
    pytest.fail("table")
