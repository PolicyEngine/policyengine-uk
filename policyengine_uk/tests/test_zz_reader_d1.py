"""A reader's throwaway comparison. Not for merging."""

import hashlib
import importlib
import random
from collections import Counter

import numpy as np
import pytest

from policyengine_core.reforms import Reform
from policyengine_uk import CountryTaxBenefitSystem, Simulation

NAMES = [
    "council_tax_reduction_applicable_amount",
    "council_tax_reduction_premiums",
    "council_tax_reduction_enhanced_disability_premium",
    "council_tax_reduction_working_age_earnings_disregard",
]


class main_rules(Reform):
    def apply(self):
        for name in NAMES:
            module = importlib.import_module("policyengine_uk.tests.zz_main_d1." + name)
            self.update_variable(getattr(module, name))


REGION = dict(CARDIFF="WALES", POWYS="WALES", GLASGOW_CITY="SCOTLAND", FIFE="SCOTLAND", BELFAST="NORTHERN_IRELAND", OXFORD="SOUTH_EAST")
PLACES = ["MERTON", "NEWHAM", "KINGSTON_UPON_THAMES"] * 5 + ["CARDIFF", "GLASGOW_CITY", "WANDSWORTH", "OXFORD", "BELFAST"]
N = 330
L3 = ("MERTON", "NEWHAM", "KINGSTON_UPON_THAMES")


def draw(year):
    r = random.Random(f"d1-3612-{year}")
    homes = []
    for _ in range(N):
        flags = r.random() < 0.5

        def adult(ages):
            a = dict(age=r.choice(ages))
            if r.random() < 0.6:
                a["employment_income"] = r.choice([0, 1000, 5200, 9500, 11000, 14000, 21000])
                a["weekly_hours"] = r.choice([0, 12, 16, 16, 30, 37])
            if r.random() < 0.12:
                a["self_employment_income"] = r.choice([-3000, 0, 4000])
            if r.random() < 0.4:
                a["private_pension_income"] = r.choice([0, 2500, 6000, 9000])
            if r.random() < 0.45:
                a["esa_contrib"] = r.choice([0, 500, 4000, 7000])
            if r.random() < 0.12:
                a["is_disabled_for_benefits"] = True
            if r.random() < 0.12:
                a["pip_dl_category"] = r.choice(["STANDARD", "ENHANCED"])
            if r.random() < 0.05:
                a["carers_allowance"] = 3500
            if flags:
                for n in ("esa_includes_support_component", "uc_limited_capability_for_work", "uc_limited_capability_for_WRA", "had_main_phase_esa_claim", "has_converted_esa_award", "receives_limited_capability_for_work_credits"):
                    if r.random() < 0.3:
                        a[n] = r.random() < 0.65
            return a

        fam = [("a", adult([18, 21, 24, 25, 34, 47, 58, 65, 67, 80]))]
        if r.random() < 0.5:
            b = adult([20])
            b["age"] = max(18, fam[0][1]["age"] + r.choice([-6, 0, 4]))
            fam.append(("b", b))
            if r.random() < 0.6:
                r.choice(fam)[1]["is_council_tax_reduction_applicant"] = True
        for j in range(r.choice([0, 0, 1, 2, 3])):
            c = dict(age=r.choice([0, 4, 9, 13, 17]))
            if r.random() < 0.6:
                c["childcare_expenses"] = r.choice([0, 1500, 6000, 9000, 15000])
            fam.append((f"c{j}", c))
        bens = [(fam, dict(would_claim_uc=r.random() < 0.1))]
        if r.random() < 0.2:
            bens.append(([("n", adult([19, 26, 44, 70]))], dict(would_claim_uc=False)))
        homes.append((r.choice(PLACES), bens, dict(council_tax=r.choice([0, 700, 1500, 2400]), savings=r.choice([0, 0, 0, 7000, 15999]))))
    return homes


def situation(year, homes, known):
    people, benunits, households = {}, {}, {}
    for i, (place, bens, home) in enumerate(homes):
        members = []
        for j, (fam, facts) in enumerate(bens):
            names = [f"{n}{j}_{i}" for n, _ in fam]
            for (n, f), key in zip(fam, names):
                assert set(f) <= known, set(f) - known
                people[key] = {k: {year: v} for k, v in f.items()}
            members += names
            assert set(facts) <= known, set(facts) - known
            benunits[f"f{j}_{i}"] = {"members": names, "would_claim_council_tax_reduction": {year: True}, **{k: {year: v} for k, v in facts.items()}}
        households[f"h{i}"] = {"members": members, "region": {year: REGION.get(place, "LONDON")}, "local_authority": {year: place}, **{k: {year: v} for k, v in home.items()}}
    return dict(people=people, benunits=benunits, households=households)


CTR = "simulated_council_tax_reduction_benunit"
P = "council_tax_reduction_working_age_"
OUT = [CTR, "council_tax_reduction_applicable_amount", "council_tax_reduction_applicable_income", P + "earnings_disregard", "council_tax_benefit"]
FACTS = ["council_tax_reduction_pensioner", P + "has_universal_credit", "disability_premium", "council_tax_reduction_head_applies_alone"]


def run(year, homes, known, *reform):
    sim = Simulation(situation=situation(year, homes, known), **(dict(reform=reform[0]) if reform else {}))
    return sim, {n: np.asarray(sim.calculate(n, year, map_to="benunit") if n == "council_tax_benefit" else sim.calculate(n, year), float) for n in OUT}, np.asarray(sim.calculate("household_net_income", year), float)


RATES = {2023: (84.80, 67.20, 33.70, 44.70, 19.55, 27.90), 2024: (90.50, 71.70, 35.95, 47.70, 20.85, 29.75), 2025: (92.05, 72.90, 36.55, 48.50, 21.20, 30.25), 2026: (95.55, 75.65, 37.95, 50.35, 22.00, 31.40)}


def decisions(p):
    """My reading of the inputs: (limited capability, support, component claim)."""
    esa, conv = p.get("esa_contrib", 0) > 0, p.get("has_converted_esa_award", False)
    lcw, wra, inc = (p.get(k) for k in ("uc_limited_capability_for_work", "uc_limited_capability_for_WRA", "esa_includes_support_component"))
    current = esa or conv
    support = bool(wra) or (current and inc is True) or (esa and inc is None and lcw is not True and wra is not False)
    work = bool(lcw) or support or conv
    return work, support, work and (current or p.get("had_main_phase_esa_claim", False))


def test_table():
    known = set(CountryTaxBenefitSystem().variables)
    lines, count, shown = [], Counter(), Counter()
    for year in (2015, 2017, 2019, 2021, 2022, 2023, 2024, 2025, 2026, 2028):
        homes = draw(year)
        s0, old, net0 = run(year, homes, known, main_rules)
        sim, new, net1 = run(year, homes, known)
        f = {n: np.asarray(sim.calculate(n, year), float) for n in FACTS}
        dp = np.asarray(s0.calculate("disability_premium", year), float) / 52
        edp = np.asarray(s0.calculate("council_tax_reduction_enhanced_disability_premium", year), float) / 52
        head = np.asarray(sim.calculate("is_benunit_head", year), bool)
        assert all(np.isfinite(v).all() for v in new.values())
        lines.append(f"{year} oldhash {hashlib.sha256(np.round(np.concatenate([old[n] for n in OUT[:4]]), 1).tobytes()).hexdigest()[:10]} oldsum {old[CTR].sum():.2f} newsum {new[CTR].sum():.2f} net moved {(abs(net1 - net0) > 0.011).sum()}")
        fams = [(i, place, fam) for i, (place, bens, _) in enumerate(homes) for fam, _ in bens]
        k = 0
        for b, (i, place, fam) in enumerate(fams):
            heads = head[k : k + len(fam)]
            k += len(fam)
            o = [round(float(old[n][b]), 2) for n in OUT[:4]]
            z = [round(float(new[n][b]), 2) for n in OUT[:4]]
            ch = any(abs(p - q) > 0.011 for p, q in zip(o, z))
            covered = place in L3 and (year >= 2025 or (place == "NEWHAM" and year >= 2023)) and not f["council_tax_reduction_pensioner"][b] and not f[P + "has_universal_credit"][b]
            if not covered:
                count[f"outside {'MOVED' if ch else 'same'}"] += 1
                if ch and shown["out"] < 6:
                    shown["out"] += 1
                    lines.append(f"OUT {year} {place} {o} {z}")
                continue
            ad = [(p, h) for (n, p), h in zip(fam, heads) if n in "abn"]
            flags = any(x in p for p, _ in ad for x in ("esa_includes_support_component", "uc_limited_capability_for_work", "uc_limited_capability_for_WRA", "had_main_phase_esa_claim", "has_converted_esa_award"))
            count[f"{year} {place[:3]} {'flags' if flags else 'plain'} {'same' if not ch else 'gain' if z[0] > o[0] + 0.005 else 'LOSE' if z[0] < o[0] - 0.005 else 'other'}"] += 1
            if z[0] < o[0] - 0.005 and shown["lose"] < 9:
                shown["lose"] += 1
                lines.append(f"LOSE {year} {place[:3]} {o} {z} {[p for p, _ in ad]} k{len(fam) - len(ad)}")
            if z[3] < o[3] - 0.011 and not flags and shown["disr"] < 5:
                shown["disr"] += 1
                lines.append(f"DISR {year} {place[:3]} {o} {z} {[p for p, _ in ad]} {[p for n, p in fam if n[0] == 'c']}")
            if year not in RATES or f["council_tax_reduction_head_applies_alone"][b]:
                continue
            old25, young, wrac, supp, e1, e2 = RATES[year]
            named = [p for p, _ in ad if p.get("is_council_tax_reduction_applicant")]
            app = named[0] if named else next((p for p, h in ad if h), ad[0][0])
            others = [p for p, _ in ad if p is not app]
            lcw, support, claim = decisions(app)
            couple = len(ad) == 2
            want = 0.0
            dp_left = dp[b]
            if lcw and dp[b] > 0:
                want -= dp[b]
                dp_left = 0
            if support and edp[b] < 0.01:
                want += e2 if couple else e1
            comp = 0
            if dp_left < 0.01:
                if claim:
                    comp = supp if support else wrac
                else:
                    for q in others:
                        w_, s_, c_ = decisions(q)
                        if c_:
                            comp = supp if s_ else wrac
            want += comp
            if comp and not couple and len(fam) == 1 and app["age"] < 25:
                want += old25 - young
            got = (z[1] - o[1]) / 52
            ok = abs(want - got) < 0.02
            count["amount " + ("ok" if ok else "BAD") + (" flags" if flags else " plain")] += 1
            if not ok and shown["bad"] < 14:
                shown["bad"] += 1
                lines.append(f"BAD {year} {place[:3]} want {want:.2f} got {got:.2f} dp {dp[b]:.2f} edp {edp[b]:.2f} {[p for p, _ in ad]} k{len(fam) - len(ad)}")
    ks = sorted(count)
    for k in range(0, len(ks), 7):
        lines.append(" | ".join(f"{x}: {count[x]}" for x in ks[k : k + 7]))

    # Single cases, 2026. Bill 1,500 pounds.
    esa = dict(esa_contrib=4000)
    app = dict(is_council_tax_reduction_applicant=True)
    kid = dict(age=5, childcare_expenses=9000)
    cases = {
        "single esa only": [dict(age=40, private_pension_income=8000, **esa)],
        "single esa, support T, LCW T": [dict(age=40, private_pension_income=8000, esa_includes_support_component=True, uc_limited_capability_for_work=True, **esa)],
        "single esa, support T, LCW T, WRA T": [dict(age=40, private_pension_income=8000, esa_includes_support_component=True, uc_limited_capability_for_work=True, uc_limited_capability_for_WRA=True, **esa)],
        "single esa, WRA F": [dict(age=40, private_pension_income=8000, uc_limited_capability_for_WRA=False, **esa)],
        "single esa, WRA F, LCW F": [dict(age=40, private_pension_income=8000, uc_limited_capability_for_WRA=False, uc_limited_capability_for_work=False, **esa)],
        "single esa, support F": [dict(age=40, private_pension_income=8000, esa_includes_support_component=False, **esa)],
        "disabled worker applies, partner esa, childcare": [dict(age=40, employment_income=9500, weekly_hours=30, pip_dl_category="STANDARD", is_disabled_for_benefits=True, private_pension_income=8000, **app), dict(age=40, **esa), kid],
        "same, 12500 pay": [dict(age=40, employment_income=12500, weekly_hours=30, is_disabled_for_benefits=True, private_pension_income=4000, **app), dict(age=40, **esa), kid],
        "worker on esa applies, partner esa, childcare": [dict(age=40, employment_income=9500, weekly_hours=16, private_pension_income=8000, **app, **esa), dict(age=40, **esa), kid],
        "worker applies, partner esa, childcare": [dict(age=40, employment_income=9500, weekly_hours=16, private_pension_income=8000, **app), dict(age=40, **esa), kid],
    }
    for place in L3:
        homes = []
        for people in cases.values():
            fam = [("abc"[i] if "childcare_expenses" not in p else "c0", p) for i, p in enumerate(people)]
            homes.append((place, [(fam, dict(would_claim_uc=False))], dict(council_tax=1500, savings=0)))
        _, old, _ = run(2026, homes, known, main_rules)
        _, new, _ = run(2026, homes, known)
        for i, name in enumerate(cases):
            lines.append(f"CASE {place[:3]} {name}: main {[round(float(old[n][i]), 2) for n in OUT[:4]]} branch {[round(float(new[n][i]), 2) for n in OUT[:4]]}")
    pytest.fail("\n".join(lines), pytrace=False)
