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
    "council_tax_reduction_working_age_applicable_income",
    "council_tax_reduction_working_age_earnings_disregard",
    "council_tax_reduction_working_age_unearned_income",
]


class main_rules(Reform):
    def apply(self):
        for name in NAMES:
            module = importlib.import_module("policyengine_uk.tests.zz_main_d1." + name)
            self.update_variable(getattr(module, name))


REGION = dict(CARDIFF="WALES", POWYS="WALES", GLASGOW_CITY="SCOTLAND", FIFE="SCOTLAND", BELFAST="NORTHERN_IRELAND", OXFORD="SOUTH_EAST")
PLACES = ["CARDIFF"] * 4 + ["POWYS"] * 3 + ["GLASGOW_CITY"] * 4 + ["FIFE"] * 2 + ["MERTON", "NEWHAM", "WANDSWORTH", "OXFORD", "BELFAST"]
N = 330


def draw(year):
    r = random.Random(f"d1-3638-{year}")
    homes = []
    for _ in range(N):
        def adult(ages):
            a = dict(age=r.choice(ages))
            k = r.random()
            if k < 0.7:
                a["employment_income"] = r.choice([0, 260, 1149.2, 1150, 1409.2, 1409.19, 1929.2, 2189.2, 4000, 7000, 11000, 18000])
            if k > 0.6:
                a["self_employment_income"] = r.choice([-4000, 0, 900, 1500, 3000, 12000])
            a["weekly_hours"] = r.choice([0, 8, 14, 15.9, 16, 16, 20, 29.9, 30, 30, 37])
            if r.random() < 0.45:
                a["private_pension_income"] = r.choice([0, 1500, 4000, 7000])
            if r.random() < 0.12:
                a["is_disabled_for_benefits"] = True
            if r.random() < 0.08:
                a["pip_dl_category"] = "STANDARD"
            if r.random() < 0.07:
                a["carers_allowance"] = 3500
            if r.random() < 0.08:
                a["esa_contrib"] = 4000
            if r.random() < 0.1:
                a["spousal_maintenance_income"] = r.choice([600, 4000])
            if r.random() < 0.05:
                a["afcs"] = 2000
            if r.random() < 0.05:
                a["savings_interest_income"] = 300
            return a

        fam = [("a", adult([18, 22, 24, 25, 33, 41, 52, 59, 64, 67, 78]))]
        if r.random() < 0.45:
            b = adult([20])
            b["age"] = max(18, fam[0][1]["age"] - r.choice([0, 1, 6]))
            fam.append(("b", b))
        for j in range(r.choice([0, 0, 1, 2, 3])):
            c = dict(age=r.choice([0, 4, 9, 13, 16]))
            if r.random() < 0.6:
                c["childcare_expenses"] = r.choice([0, 700, 3000, 7800, 15000])
            fam.append((f"c{j}", c))
        uc = r.random() < 0.12
        facts = dict(would_claim_uc=uc)
        if not uc:
            k = r.random()
            if k < 0.75:
                facts["working_tax_credit"] = r.choice([0, 1, 889.2, 889.21, 600, 1500, 3100, 8000])
                facts["child_tax_credit"] = r.choice([0, 0, 545, 3500])
            else:
                facts["would_claim_WTC"] = True
                facts["would_claim_CTC"] = True
            if r.random() < 0.3:
                facts["WTC_worker_element"] = r.choice([0, 810])
        bens = [(fam, facts)]
        if r.random() < 0.2:
            bens.append(([("n", adult([19, 26, 44, 70]))], dict(would_claim_uc=False, working_tax_credit=r.choice([0, 1500]), child_tax_credit=0)))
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
OUT = [CTR, P + "applicable_income", P + "earnings_disregard", P + "unearned_income", "council_tax_benefit"]
FACTS = [P + "earned_income", P + "employed_earned_income", P + "childcare_deduction", P + "has_universal_credit", "working_tax_credit", "child_tax_credit", "WTC_worker_element", "council_tax_reduction_pensioner", "is_council_tax_reduction_lone_parent", "disability_premium", "council_tax_reduction_severe_disability_premium", P + "carers", "council_tax_reduction_head_applies_alone"]


def run(year, homes, known, *reform):
    sim = Simulation(situation=situation(year, homes, known), **(dict(reform=reform[0]) if reform else {}))
    return sim, {n: np.asarray(sim.calculate(n, year, map_to="benunit") if n == "council_tax_benefit" else sim.calculate(n, year), float) for n in OUT}, np.asarray(sim.calculate("household_net_income", year), float)


def test_table():
    known = set(CountryTaxBenefitSystem().variables)
    lines, count, shown = [], Counter(), Counter()
    for year in range(2015, 2027):
        homes = draw(year)
        _, old, net0 = run(year, homes, known, main_rules)
        sim, new, net1 = run(year, homes, known)
        f = {n: np.asarray(sim.calculate(n, year), float) for n in FACTS}
        assert all(np.isfinite(v).all() for v in new.values())
        lines.append(f"{year} oldhash {hashlib.sha256(np.round(np.concatenate([old[n] for n in OUT[:4]]), 1).tobytes()).hexdigest()[:10]} oldsum {old[CTR].sum():.2f} newsum {new[CTR].sum():.2f} net moved {(abs(net1 - net0) > 0.011).sum()}")
        fams = [(i, place, fam) for i, (place, bens, _) in enumerate(homes) for fam, _ in bens]
        for b, (i, place, fam) in enumerate(fams):
            country = REGION.get(place, "ENGLAND")
            o = [old[n][b] for n in OUT[:4]]
            z = [new[n][b] for n in OUT[:4]]
            ch = any(abs(p - q) > 0.011 for p, q in zip(o, z))
            count[f"{year} {country[:5]} {'same' if not ch else 'gain' if z[0] > o[0] + 0.005 else 'LOSE' if z[0] < o[0] - 0.005 else 'other'}"] += 1
            ad = [p for n, p in fam if n in "abn"]
            kids = len(fam) - len(ad)
            scheme = (country == "WALES" or (country == "SCOTLAND" and year >= 2022)) and year < 2025
            if f["council_tax_reduction_pensioner"][b] or f[P + "has_universal_credit"][b] or not scheme or f["council_tax_reduction_head_applies_alone"][b]:
                kind = "pension" if f["council_tax_reduction_pensioner"][b] else "uc" if f[P + "has_universal_credit"][b] else "nation/year" if not scheme else "alone"
                count[f"outside {kind} {'MOVED' if ch else 'same'}"] += 1
                if ch and shown["out"] < 6:
                    shown["out"] += 1
                    lines.append(f"OUT {year} {place} {kind} {np.round(o,2).tolist()} {np.round(z,2).tolist()}")
                continue
            # The law, by hand.
            w = [p.get("weekly_hours", 0) for p in ad]
            wtc = f["working_tax_credit"][b]
            pay = f[P + "earned_income"][b]
            tested = f[P + "employed_earned_income"][b] if country == "SCOTLAND" else pay
            care = f[P + "childcare_deduction"][b]
            couple, lone = len(ad) == 2, f["is_council_tax_reduction_lone_parent"][b] > 0
            dis = f["disability_premium"][b] > 0
            cond = (
                any(h >= 30 and p["age"] >= 25 for h, p in zip(w, ad))
                or (kids > 0 and max(w) >= 16)
                or any((p.get("is_disabled_for_benefits") or 0) and h >= 16 for h, p in zip(w, ad))
                or (dis and not couple and max(w) >= 16)
            )
            element = wtc > 0 and f["WTC_worker_element"][b] > 0
            if f[P + "carers"][b] > 0:
                base = None
            else:
                rate = 25 if lone else 20 if dis or f["council_tax_reduction_severe_disability_premium"][b] > 0 else 10 if couple else 5
                base = min(rate, pay / 52)
            if base is None:
                count["law skipped carer"] += 1
                continue
            covers = tested > 0 and tested >= (base + 17.10) * 52 + care - 1e-6
            D = min(pay, 52 * (base + (17.10 if (cond or element) and covers else 0)))
            cred = min(wtc, 889.2) if (cond or element) and not covers else 0
            unearned = o[3] - cred
            ok = abs(z[2] - D) < 0.05 and abs(z[3] - unearned) < 0.05
            count["law " + ("ok" if ok else "BAD") + (" moved" if ch else "")] += 1
            if abs(z[2] - o[2]) > 0.011:
                count["earnings disregard moved"] += 1
                if shown["D"] < 8:
                    shown["D"] += 1
                    lines.append(f"DISR {year} {place} {np.round(o,2).tolist()} {np.round(z,2).tolist()} {ad} kids {kids} wtc {wtc:.2f}")
            if not ok and shown["bad"] < 14:
                shown["bad"] += 1
                lines.append(f"BAD {year} {place} want {D:.2f} {unearned:.2f} old {np.round(o,2).tolist()} new {np.round(z,2).tolist()} wtc {wtc:.1f} el {element} care {care:.0f} {ad} k{kids}")
    # A reform of the Welsh amount must move both halves together.
    year, homes = 2023, draw(2023)
    up = {"gov.local_authorities.wales.council_tax_reduction.working_age.earnings_disregard.additional": {"2023-01-01.2023-12-31": 37.10}}
    _, base, _ = run(year, homes, known)
    _, high, _ = run(year, homes, known, up)
    d = {n: high[n] - base[n] for n in OUT[:4]}
    lines.append(f"REFORM 37.10 ctr up {(d[CTR] > 0.01).sum()} down {(d[CTR] < -0.01).sum()} unearned moves {Counter(np.round(d[OUT[3]], 1).tolist()).most_common(6)} disregard moves {Counter(np.round(d[OUT[2]], 1).tolist()).most_common(6)}")
    ks = sorted(count)
    for k in range(0, len(ks), 7):
        lines.append(" | ".join(f"{x}: {count[x]}" for x in ks[k : k + 7]))
    pytest.fail("\n".join(lines), pytrace=False)
