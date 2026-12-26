"""Throwaway comparison table. Not for merging."""
import base64, hashlib, random, zlib, json
import numpy as np
import pytest
from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
L3 = ["MERTON", "NEWHAM", "KINGSTON_UPON_THAMES"]
PLACES = [("LONDON", a) for a in L3] * 4 + [
    ("LONDON", "CAMDEN"), ("LONDON", "WANDSWORTH"), ("LONDON", "WESTMINSTER"),
    ("SCOTLAND", "GLASGOW_CITY"), ("WALES", "CARDIFF"),
    ("NORTHERN_IRELAND", "BELFAST"), ("NORTH_WEST", "MANCHESTER"),
]


def adult(r, mode, lo=17, hi=64):
    p = {"age": r.choice([lo, 18, 24, 25, 40, r.randint(lo, hi), r.randint(lo, hi)])}
    esa = r.random() < 0.4
    if esa:
        p["esa_contrib"] = r.choice([300, 4000, 7200])
    if r.random() < 0.45:
        p["employment_income"] = r.choice([0, 2500, 5200, 9000, 12000, 14000, 26000, r.randint(1, 30000)])
        p["weekly_hours"] = r.choice([0, 10, 15.9, 16, 24, 29.9, 30, 40])
    if r.random() < 0.15:
        p["self_employment_income"] = r.choice([-4000, 0, 3000, 11000])
    if r.random() < 0.2:
        p["private_pension_income"] = r.choice([3000, 8000])
    if r.random() < 0.3:
        p["is_disabled_for_benefits"] = True
        if r.random() < 0.7:
            p["pip_dl_category"] = r.choice(["STANDARD", "ENHANCED"])
    if mode:
        g = r.choice(["work", "support", "assess"]) if esa else r.choice(["no"] * 5 + ["lcw", "wra"])
        p["uc_limited_capability_for_work"] = g in ("work", "lcw")
        p["uc_limited_capability_for_WRA"] = g == "wra" or (g == "support" and r.random() < 0.5)
        p["esa_includes_support_component"] = g == "support"
        if not esa and r.random() < 0.5:
            p["had_main_phase_esa_claim"] = True
        if r.random() < 0.03:
            p["has_converted_esa_award"] = True
    return p


def build(r, n, mode, simple):
    people, units, homes = {}, {}, {}
    for h in range(n):
        region, area = ("LONDON", r.choice(L3)) if simple else r.choice(PLACES)
        members = []
        nf = 1 if simple or r.random() < 0.75 else 2
        for f in range(nf):
            m = []
            top = 64 if simple else 85
            for a in range(r.choice([1, 2])):
                k = f"h{h}f{f}a{a}"
                people[k] = adult(r, mode, 18 if simple else 17, top)
                m.append(k)
            if r.random() < 0.5:
                people[m[r.randrange(len(m))]]["is_council_tax_reduction_applicant"] = True
            for c in range(r.choice([0, 0, 1, 2])):
                k = f"h{h}f{f}c{c}"
                people[k] = {"age": r.randint(0, 14)}
                if r.random() < 0.15:
                    people[k]["is_disabled_for_benefits"] = True
                if not simple and r.random() < 0.2:
                    people[k]["childcare_expenses"] = r.choice([2000, 9000])
                m.append(k)
            u = {"members": m, "would_claim_uc": (not simple) and r.random() < 0.3,
                 "would_claim_council_tax_reduction": True}
            units[f"h{h}f{f}"] = u
            members += m
        homes[f"h{h}"] = {"members": members, "region": region, "local_authority": area,
                          "council_tax": r.choice([0, 1500, 1500, 3000, 900])}
    return people, units, homes


def sim(year, people, units, homes, known, **k):
    def f(d):
        return {n: {a: (v if a == "members" else {year: v}) for a, v in x.items()
                    if a == "members" or a in known} for n, x in d.items()}
    return Simulation(situation={"people": f(people), "benunits": f(units), "households": f(homes)}, **k)


BU = ["simulated_council_tax_reduction_benunit", "council_tax_reduction_applicable_amount",
      "council_tax_reduction_applicable_income", "council_tax_reduction_working_age_earnings_disregard",
      "council_tax_reduction_premiums", "council_tax_reduction_enhanced_disability_premium"]


def known_inputs():
    from policyengine_uk.simulation import CountryTaxBenefitSystem
    return set(CountryTaxBenefitSystem().variables)


def pack(rows):
    s = base64.b85encode(zlib.compress(json.dumps(rows, separators=(",", ":")).encode(), 9)).decode()
    return s


def emit(tag, rows, extra=()):
    s = pack(rows)
    out = list(extra) + [f"{tag}:{i:03d}:{s[j:j+380]}" for i, j in enumerate(range(0, len(s), 380))]
    pytest.fail("\n".join(out), pytrace=False)


def test_general():
    known = known_inputs()
    rows, hashes = [], []
    for year in range(2015, 2031):
        for mode in (0, 1):
            r = random.Random(year * 10 + mode + 77)
            p, u, h = build(r, 60, mode, False)
            kw = {}
            if year in (2025, 2028):
                kw = {"reform": {"gov.hmrc.income_tax.rates.uk[0].rate": {f"{year}-01-01.{year}-12-31": 0.25}}}
            s = sim(year, p, u, h, known, **kw)
            vals = [np.round(np.asarray(s.calculate(v, year), float), 2) for v in BU]
            net = np.round(np.asarray(s.calculate("household_net_income", year), float), 2)
            ids = list(h)
            net_u = [net[ids.index(k.split("f")[0])] for k in u]
            out = []
            for i, k in enumerate(u):
                a = h[k.split("f")[0]]["local_authority"]
                row = [float(v[i]) for v in vals] + [float(net_u[i])]
                if a in L3 and year >= 2023:
                    rows.append([year, mode, k] + row)
                else:
                    out.append(row)
            hashes.append(f"H {year} {mode} {len(out)} {hashlib.sha256(repr(out).encode()).hexdigest()[:12]}")
    emit("G", rows, hashes)


def test_oracle():
    known = known_inputs()
    branch = "had_main_phase_esa_claim" in known
    rows, msgs, n, bad = [], [], 0, 0
    COMP = {"NEWHAM": {2023: (33.70, 44.70), 2024: (35.95, 47.70)}}
    LATE = {2025: (36.55, 48.50), 2026: (37.95, 50.35)}
    PA = {2023: (67.20, 84.80, 133.30), 2024: (71.70, 90.50, 142.25), 2025: (72.90, 92.05, 144.65), 2026: (75.65, 95.55, 150.15)}
    DP = {2023: (39.85, 56.80), 2024: (42.50, 60.60), 2025: (43.20, 61.65), 2026: (44.85, 64.00)}
    ED = {2023: (19.55, 27.90), 2024: (20.85, 29.75), 2025: (21.20, 30.25), 2026: (22.00, 31.40)}
    for year in (2023, 2024, 2025, 2026):
        for mode in (0, 1):
            r = random.Random(year * 100 + mode)
            p, u, h = build(r, 200, mode, True)
            s = sim(year, p, u, h, known)
            c = lambda v: np.asarray(s.calculate(v, year), float)
            aa, inc, dis, aw, prem = (c(v) for v in BU[1:4] + [BU[0], BU[4]])
            earned = c("council_tax_reduction_working_age_earned_income")
            ppl = list(p)
            head = dict(zip(ppl, c("is_benunit_head")))
            enh = dict(zip(ppl, c("meets_council_tax_reduction_enhanced_disability_premium_condition")))
            pe = dict(zip(ppl, c("council_tax_reduction_working_age_person_earned_income")))
            pens = c("council_tax_reduction_pensioner")
            uc = c("universal_credit")
            sdp = c("council_tax_reduction_severe_disability_premium")
            carer = c("council_tax_reduction_carer_premium")
            kids = c("council_tax_reduction_local_working_age_child_amounts")
            for i, (k, b) in enumerate(u.items()):
                area = h[k.split("f")[0]]["local_authority"]
                bill = h[k.split("f")[0]]["council_tax"]
                if pens[i] or uc[i] or (area != "NEWHAM" and year < 2025):
                    continue
                n += 1
                ad = [m for m in b["members"] if "a" in m.split("f")[1]]
                ch = [m for m in b["members"] if m not in ad]
                named = [a for a in ad if p[a].get("is_council_tax_reduction_applicant")]
                ap = named[0] if named else [a for a in ad if head[a]][0]
                def lcwra(a):
                    q = p[a]; cur = q.get("esa_contrib", 0) > 0 or q.get("has_converted_esa_award", False)
                    if mode:
                        sup = q["uc_limited_capability_for_WRA"] or (cur and q["esa_includes_support_component"])
                        return q["uc_limited_capability_for_work"] or sup or q.get("has_converted_esa_award", False), sup
                    return q.get("esa_contrib", 0) > 0, q.get("esa_contrib", 0) > 0
                L = {a: lcwra(a) for a in ad}
                cp = len(ad) == 2
                dpq = {a: bool(p[a].get("is_disabled_for_benefits")) for a in ad}
                dp = any(dpq.values()) and not L[ap][0]
                claim = lambda a: p[a].get("esa_contrib", 0) > 0 or p[a].get("had_main_phase_esa_claim") or p[a].get("has_converted_esa_award")
                q = {a: bool(claim(a) and L[a][0]) for a in ad}
                rates = (COMP["NEWHAM"].get(year) if year < 2025 else LATE[year])
                who = [a for a in [ap] + ad if q[a]]
                comp = 0 if dp or not who else rates[L[who[0]][1]]
                lone = bool(ch) and not cp
                age = max(p[a]["age"] for a in ad)
                pa = PA[year][2] if cp else PA[year][1] if (lone or age >= 25 or comp) else PA[year][0]
                wk = pa + comp + (DP[year][cp] if dp else 0) + (ED[year][cp] if any(enh[a] for a in ad) or L[ap][1] else 0)
                want = 52 * wk + sdp[i] + carer[i] + kids[i]
                e = earned[i] / 52
                base = 25 if lone else 20 if dp or sdp[i] or comp else 10 if cp else 5
                hrs = {a: p[a].get("weekly_hours", 0) for a in ad}
                rem = {a: hrs[a] >= 16 for a in ad}
                cond = any(hrs[a] >= 30 and p[a]["age"] >= 25 for a in ad) or (cp and ch and area == "NEWHAM" and any(rem.values())) or (lone and any(rem.values())) \
                    or ((dp or comp) and ((not cp and rem[ad[0]]) or any(rem[a] and (dpq[a] or q[a]) for a in ad)))
                add = 17.10 if cond and round(e, 4) >= base + 17.10 else 0
                wd = 52 * min(e, base + add)
                exempt = any(p[a].get("esa_contrib", 0) > 0 and 0 < pe[a] / 52 <= 230 for a in ad) or carer[i]
                tap = .25 if area == "NEWHAM" and year >= 2025 else .20
                mx = {"NEWHAM": .9 if year < 2025 else .7}.get(area, 1.0)
                gap = [round(aa[i] - want, 2), 0 if exempt else round(dis[i] - wd, 2)]
                waw = max(0, bill * mx - tap * max(0, inc[i] - aa[i]))
                gap.append(round(aw[i] - waw, 2))
                rows.append([year, mode, k] + gap)
                if any(abs(x) > .05 for x in gap):
                    bad += 1
                    if len(msgs) < 45:
                        msgs.append(f"{year} {mode} {k} {area[:3]} {gap} comp={comp} dp={dp} ap={ap} " + json.dumps({a: p[a] for a in b['members']}).replace('"', '')[:260])
    aagap = sum(abs(x[3]) > .05 for x in rows); dgap = sum(abs(x[4]) > .05 for x in rows); agap = sum(abs(x[5]) > .05 for x in rows)
    pytest.fail("\n".join([f"ORACLE branch={branch} n={n} bad={bad} amount={aagap} disregard={dgap} award={agap}"] + msgs), pytrace=False)
