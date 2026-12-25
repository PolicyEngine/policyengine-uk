"""Throwaway: foster parents' free hours against the regulations, read by hand."""
import numpy as np
import pytest
from policyengine_uk import Simulation

F = "foster_parent_work_agreed_for_free_hours"; L = "is_looked_after_by_local_authority"; LC = "uc_limited_capability_for_WRA"
PC = "extended_childcare_entitlement_per_child"

def build(year, fams, two=False, reform=None):
    """fams: list of (adults, kids, region, benunit extras). Two families share a home if two."""
    P, B, H = {}, {}, {}
    for i, (ad, kids, reg, bx) in enumerate(fams):
        m = []
        for n, d in [(f"f{i}a{j}", dict(x, is_parent=True)) for j, x in enumerate(ad)] + [(f"f{i}c{j}", x) for j, x in enumerate(kids)]:
            P[n] = {k: {year: v} for k, v in d.items()}; m.append(n)
        B[f"f{i}"] = dict({"members": m}, **{k: {year: v} for k, v in bx.items()})
        h = f"h{i // 2 if two else i}"
        H.setdefault(h, {"members": [], "region": {year: reg}})["members"] += m
    names = list(P)
    s = Simulation(situation={"people": P, "benunits": B, "households": H}, reform=reform)
    return s, names

def kid(year, age=3, md=115, **x): return dict({"age": age, "date_of_birth": (year - age) * 10000 + md}, **x)

@pytest.mark.parametrize("part", [0, 1, 2, 3])
def test_oracle(part):
    out = []; n = gain = bad = lose = 0; kinds = {}
    for year in list(range(2015, 2028))[part::4]:
        rng = np.random.default_rng(year + 5); fams = []; meta = []
        fams += [([{"age": 40, "employment_income": 40000}], [kid(year)], "LONDON", {})] * 2
        while len(fams) < 400:
            reg = str(rng.choice(["LONDON", "NORTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"], p=[.45, .3, .08, .08, .09])) if len(fams) % 2 == 0 else fams[-1][2]
            ad = [{"age": int(rng.choice([19, 24, 35, 38, 60])), "employment_income": float(rng.choice([1000, 5000, 30000, 100000, 100001])),
                   F: bool(rng.random() < .5), LC: bool(rng.random() < .2)} for _ in range(int(rng.integers(1, 3)))]
            kids = [kid(year, **{L: bool(rng.random() < .5)}) for _ in range(int(rng.integers(1, 4)))]
            fams.append((ad, kids, reg, {}))
        s, names = build(year, fams, two=True); got = dict(zip(names, s.calculate(PC, year))); mw = dict(zip(names, s.calculate("minimum_wage", year)))
        off = [([{k: v for k, v in a.items() if k != F} for a in ad], kd, r, b) for ad, kd, r, b in fams]
        s0, _ = build(year, off, two=True); old = dict(zip(names, s0.calculate(PC, year))); ref = float(got["f0c0"])
        for i, (ad, kids, reg, _) in enumerate(fams):
            if i < 2: continue
            cap = [a["employment_income"] <= 100000 for a in ad]; mn = [a["employment_income"] >= mw[f"f{i}a{j}"] * 16 * 52 for j, a in enumerate(ad)]
            nocap = year >= 2023
            def ok(waive):
                w = [cap[j] and (mn[j] or (waive and a[F])) for j, a in enumerate(ad)]
                return all(w[j] or (a[LC] and len(ad) == 2 and w[1 - j] and (cap[j] or nocap)) for j, a in enumerate(ad))
            for c, k in enumerate(kids):
                nm = f"f{i}c{c}"; n += 1; share = 1.0
                if k[L]:
                    e = any(a[F] for a in ad) and ok(True); share = 0 if year < 2018 else (2 / 3 if year == 2018 else 1)
                else: e = ok(year >= 2023)
                want = ref * share * (e and reg in ("LONDON", "NORTH_EAST"))
                gain += got[nm] > old[nm] + .01; lose += got[nm] < old[nm] - .01
                if got[nm] < old[nm] - .01 or abs(got[nm] - want) > .02:
                    bad += abs(got[nm] - want) > .02
                    key = (year >= 2023, "foster" if k[L] else "own", "LOSES" if got[nm] < old[nm] - .01 else "", "want" if want > got[nm] else ("over" if want < got[nm] - .02 else "ok"),
                           tuple((int(a["employment_income"]), "F" if a[F] else "-", "LCW" if a[LC] else "-") for a in ad))
                    kinds.setdefault(key, [0, year, float(old[nm]), float(got[nm]), want]); kinds[key][0] += 1
        out.append(f"year {year} ref {ref:.2f}")
    pytest.fail(f"\nORACLE11 part{part} children={n} gain={gain} lose={lose} bad={bad}\n" + "\n".join(out) + "\n" + "\n".join(f"K {k} {v}" for k, v in list(sorted(kinds.items(), key=str))[:18]))

def test_births():
    out = []
    for year in range(2017, 2028):
        bs = [(y, m) for y in range(year - 6, year + 1) for m in range(1, 13) if y < year or m < 10]
        fams = []
        for y, m in bs:
            for lk in (False, True):
                fams.append(([{"age": 40, "employment_income": 40000, F: lk}], [{"age": max(year - y - (m > 9), 0), "date_of_birth": y * 10000 + m * 100 + 15, L: lk}], "LONDON", {}))
        s, names = build(year, fams); v = {x: s.calculate(x, year) for x in (PC, "extended_childcare_entitlement_total_per_child", "universal_childcare_entitlement")}
        ix = {n: i for i, n in enumerate(names)}; diff = []
        for q, (y, m) in enumerate(bs):
            a, b = ix[f"f{2*q}c0"], ix[f"f{2*q+1}c0"]
            if any(abs(v[x][a] - v[x][b]) > .01 for x in v): diff.append(f"{y}-{m}:{v[PC][a]:.0f}>{v[PC][b]:.0f}")
        out.append(f"BIRTH {year} pairs={len(bs)} paid={int(sum(v[PC] > 0))} differ={len(diff)} " + " ".join(diff[:40]))
    pytest.fail("\n" + "\n".join(out))

def test_cases():
    out = []
    LV = "tax_free_childcare_qualifying_temporary_absence"; CH = "is_child_parental_leave_is_for"
    def row(tag, year, ad, kids, bx=None, reg="LONDON", reform=None):
        s, names = build(year, [(ad, kids, reg, bx or {})], reform=reform)
        kd = [i for i, n in enumerate(names) if "c" in n[1:]]
        out.append(f"C {tag} {year}: ext={[round(float(s.calculate(PC, year)[i]), 2) for i in kd]} uni={[round(float(s.calculate('universal_childcare_entitlement', year)[i]), 2) for i in kd]} tot={[round(float(s.calculate('extended_childcare_entitlement_total_per_child', year)[i]), 2) for i in kd]} fam={float(s.calculate('extended_childcare_entitlement', year)[0]):.2f}")
    a = lambda inc, f=False, **x: dict({"age": 35, "employment_income": inc, F: f}, **x)
    fk = lambda y, **x: kid(y, **dict({L: True}, **x))
    for y in (2022, 2023, 2026):
        row("own-baby leave £1000 foster", y, [a(1000, True, **{LV: True})], [kid(y, 1, 415, **{CH: True}), fk(y)])
        row("own-3yo leave-for £1000 foster", y, [a(1000, True, **{LV: True})], [kid(y, **{CH: True}), fk(y, **{CH: False})])
        row("foster child leave-for", y, [a(1000, True, **{LV: True})], [fk(y, **{CH: True})])
        row("LCW foster >100k + working partner, flag", y, [a(100001, True, **{LC: True}), a(30000)], [kid(y), fk(y)])
        row("same, no flag", y, [a(100001, False, **{LC: True}), a(30000)], [kid(y), fk(y)])
        row("carers allowance foster not flagged + partner foster flagged", y, [a(0, False, **{LC: True}), a(30000, True)], [kid(y), fk(y)])
        row("zero earnings flagged", y, [a(0, True)], [fk(y)])
        row("loss self-emp flagged", y, [a(0, True, self_employment_income=-5000.0)], [fk(y)])
        row("flag, no foster child, £1000", y, [a(1000, True)], [kid(y)])
        row("unflagged foster parent £1000 own+foster", y, [a(1000)], [kid(y), fk(y)])
    for lv in (True, False):
        for pf in (True, False):
            row(f"couple, baby born Nov 2025, mother foster on-leave={lv} £8000, partner £30000 foster={pf}", 2026, [a(8000, True, **{LV: lv}), a(30000, pf)], [kid(2026, 0, 0, **{"date_of_birth": 20251115, "age": 0}), fk(2026)])
            row(f"same but foster baby", 2026, [a(8000, True, **{LV: lv}), a(30000, pf)], [fk(2026, **{"date_of_birth": 20251115, "age": 0})])
    row("not fostering, mother on leave", 2026, [a(8000, False, **{LV: True}), a(30000)], [kid(2026, 0, 0, **{"date_of_birth": 20251115, "age": 0})])
    for cu in (True, False):
        row(f"2018 foster, claims universal {cu}", 2018, [a(30000, True)], [fk(2018)], {"would_claim_universal_childcare": cu})
        row(f"2018 own, claims universal {cu}", 2018, [a(30000)], [kid(2018)], {"would_claim_universal_childcare": cu})
        row(f"2019 foster, claims universal {cu}", 2019, [a(30000, True)], [fk(2019)], {"would_claim_universal_childcare": cu})
    row("flag on child", 2026, [a(30000)], [fk(2026, **{F: True})])
    row("reform off", 2026, [a(30000, True)], [fk(2026)], reform={"gov.dfe.extended_childcare_entitlement.foster_children_eligible": {"2015-01-01.2035-12-31": False}})
    row("reform limit 20k", 2026, [a(30000, True)], [fk(2026)], reform={"gov.dfe.extended_childcare_entitlement.income.limit": {"2015-01-01.2035-12-31": 20000}})
    row("reform from 2017-09", 2017, [a(30000, True)], [fk(2017)], reform={"gov.dfe.extended_childcare_entitlement.foster_children_eligible": {"2015-01-01.2035-12-31": True}})
    row("legacy total supplied", 2026, [a(30000, True)], [fk(2026, extended_childcare_entitlement_term_share=1.0)])
    pytest.fail("\n" + "\n".join(out))
