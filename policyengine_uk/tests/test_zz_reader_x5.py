import random
from collections import defaultdict

import numpy as np
import pytest

from policyengine_uk import Simulation

FLAG = "council_tax_reduction_applicant_has_non_dep_exemption"
AREAS = [
    ("ENGLAND", "MERTON"), ("ENGLAND", "OXFORD"), ("ENGLAND", "KINGSTON_UPON_THAMES"),
    ("ENGLAND", "NEWHAM"), ("ENGLAND", "WESTMINSTER"), ("ENGLAND", "LEEDS"),
    ("WALES", "CARDIFF"), ("SCOTLAND", "CITY_OF_EDINBURGH"), ("NORTHERN_IRELAND", "BELFAST"),
]
SHORT = dict(MERTON="Mer", OXFORD="Oxf", KINGSTON_UPON_THAMES="Kin", NEWHAM="New",
             WESTMINSTER="Wes", LEEDS="Lee", CARDIFF="Wal", CITY_OF_EDINBURGH="Sco", BELFAST="NI")


def draw(rng, year, by_category):
    country, area = rng.choice(AREAS)
    people = {}
    age = rng.choice([19, 30, 45, 60, 64, 68, 70, 85])
    p = lambda **k: {a: {year: v} for a, v in k.items()}
    people["app"] = p(age=age, is_claimant_or_partner=True,
                      employment_income=rng.choice([0, 0, 0, 5000, 15000]))
    couple = rng.random() < 0.5
    first = ["app"]
    if couple:
        people["par"] = p(age=rng.choice([16, 17, 18, 30, 50, 69, 80]), is_claimant_or_partner=True)
        first.append("par")
    units = {"one": first}
    n = rng.choice([1, 1, 1, 2])
    for i in range(n):
        weekly = rng.choice([0, 0, 100, 278.99, 279, 485, 605, 900])
        people[f"nd{i}"] = p(age=rng.choice([17, 18, 24, 40, 63]), employment_income=weekly * 52,
                             hours_worked=rng.choice([0, 15, 16, 40]) * 52)
        units[f"u{i}"] = [f"nd{i}"]
    awards = []
    for _ in range(rng.choice([1, 1, 2])):
        who = rng.choice(["app", "par" if couple else "app", "nd0"])
        kind = rng.choice(["ADP", "ADP", "ADP", "CDP", "CDP", "PIP", "DLA", "AA", "AFIP", "BLIND",
                           "HOSP", "NONE"])
        if by_category:
            if kind == "ADP":
                people[who].update(p(adp_daily_living_category=rng.choice(["STANDARD", "ENHANCED"]), has_transferred_to_adp=True))
            elif kind == "CDP":
                people[who].update(p(cdp_care_category=rng.choice(["LOWER", "MIDDLE", "HIGHER"]), has_transferred_to_cdp=True))
            elif kind == "PIP":
                people[who].update(p(pip_dl_category="STANDARD"))
            elif kind == "DLA":
                people[who].update(p(dla_sc_category="LOWER"))
            else:
                kind = "NONE"
        elif kind == "ADP":
            people[who].update(p(adp_daily_living=rng.choice([1, 3000, 4000, 5700, 0, -10])))
        elif kind == "CDP":
            people[who].update(p(cdp_care=rng.choice([1, 1400, 3900, 5700, 0, -10])))
        elif kind == "PIP":
            people[who].update(p(pip_dl=3800))
        elif kind == "DLA":
            people[who].update(p(dla_sc=1400))
        elif kind == "AA":
            people[who].update(p(attendance_allowance=3800))
        elif kind == "AFIP":
            people[who].update(p(armed_forces_independence_payment=9000))
        elif kind == "BLIND":
            people[who].update(p(is_blind=True))
        elif kind == "HOSP":
            people[who].update(p(would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay=True))
        awards.append((kind, {"app": "a", "par": "p", "nd0": "n"}[who]))
    ct = rng.choice([0, 300, 1000, 2000, 3500])
    share = rng.random() < 0.15
    return dict(country=country, area=area, people=people, units=units, ct=ct, share=share,
                awards=awards)


def build(homes, year, override=None):
    P, B, H = {}, {}, {}
    for i, h in enumerate(homes):
        for n, v in h["people"].items():
            P[f"{i}_{n}"] = dict(v)
        for u, m in h["units"].items():
            B[f"{i}_{u}"] = {"members": [f"{i}_{x}" for x in m], "would_claim_uc": {year: False},
                             "liable_for_share_of_household_rent": {year: h["share"] and u == "u0"}}
        H[f"{i}"] = {"members": [f"{i}_{n}" for n in h["people"]], "country": {year: h["country"]},
                     "local_authority": {year: h["area"]}, "council_tax": {year: h["ct"]}}
    s = Simulation(situation={"people": P, "benunits": B, "households": H})
    if override is not None:
        s.set_input(FLAG, year, override)
    return s


def flags(s, year, homes):
    """(main's list, the law's list, the model's flag) for each family"""
    c = lambda v: np.asarray(s.calculate(v, year))
    bu = s.populations["benunit"]
    hh = s.populations["household"]
    who = c("is_council_tax_reduction_applicant_or_partner")
    idx = bu.members_entity_id
    order = [int(x) for x in hh.ids]
    country = np.array([homes[i]["country"] for i in order])[hh.members_entity_id]
    area = np.array([homes[i]["area"] for i in order])[hh.members_entity_id]
    pens = c("council_tax_reduction_pensioner")[idx]
    sco = country == "SCOTLAND"
    eng = country == "ENGLAND"
    hosp = c("would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay") | c("would_receive_aa_or_dla_care_but_for_hospital_stay")
    common = (c("is_blind") | (c("attendance_allowance") > 0) | (c("pip_dl") > 0) | (c("dla_sc") > 0)
              | (c("armed_forces_independence_payment") > 0) | (hosp & ~sco))
    adp, cdp = c("adp_daily_living") > 0, c("cdp_care") > 0
    adp_law = (sco & (year >= 2022)) | (eng & (year >= 2023) & (pens | np.isin(area, ["MERTON", "OXFORD"])))
    cdp_law = sco & (year >= 2021)
    fam = lambda x: np.bincount(idx, weights=(who & x).astype(float), minlength=bu.count) > 0
    return fam(common | adp | cdp), fam(common | (adp & adp_law) | (cdp & cdp_law)), c(FLAG).astype(bool)


def check():
    out = []
    tot = defaultdict(lambda: [0, 0, 0, 0.0, 0.0])
    worse = []
    count = 0
    is_main = True
    for by_category in (False, True):
        for year in (2015, 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026, 2027):
            rng = random.Random(year * 2 + by_category)
            homes = [draw(rng, year, by_category) for _ in range(150)]
            count += len(homes)
            s = build(homes, year)
            old, law, model = flags(s, year, homes)
            is_main &= bool((old == model).all())
            got = np.asarray(s.calculate("council_tax_reduction", year))
            bh = np.array([int(x.split("_")[0]) for x in s.populations["benunit"].ids])
            by_old = np.asarray(build(homes, year, old).calculate("council_tax_reduction", year))
            by_law = np.asarray(build(homes, year, law).calculate("council_tax_reduction", year))
            for i, h in enumerate(homes):
                k = "cat" if by_category else "amt"
                f = bh == i
                a = abs(by_old[i] - by_law[i])
                b = abs(got[i] - by_law[i])
                moved = abs(got[i] - by_old[i]) > 0.005
                t = tot[(k, SHORT[h["area"]], "<21" if year < 2021 else str(year) if year < 2024 else "24+")]
                t[0] += 1
                t[1] += moved
                t[2] += b > 0.01
                t[3] += got[i] - by_old[i]
                t[4] += a
                if b > a + 0.01:
                    worse.append((k, year, i, SHORT[h["area"]], h["awards"], round(float(by_old[i] - by_law[i])), round(float(got[i] - by_law[i]))))
    out.append(f"homes {count}; model flag is main's list everywhere: {is_main}; further than main: {len(worse)} {worse[:6]}")
    rows = [f"{k[0]}/{k[1]}/{k[2]}: n{t[0]} moved{t[1]} wrong{t[2]} change{t[3]:.0f} mainerr{t[4]:.0f}" for k, t in sorted(tot.items()) if t[1] or t[2] or t[4]]
    for j in range(0, len(rows), 4):
        out.append(" | ".join(rows[j:j + 4]))
    return out


def fixed():
    """One home each: applicant 70 (or 40), adult son; the reduction on a bill of 2,000."""
    out = []
    son_kinds = {
        "plain": {},
        "SMI": {"council_tax_liability_disregard_category": "SEVERELY_MENTALLY_IMPAIRED"},
        "carer": {"has_other_council_tax_discount_disregard": True},
        "apprentice": {"council_tax_liability_disregard_category": "STUDENTS_ETC"},
        "relevant": {"is_relevant_person_for_council_tax_exemption": True},
    }
    for year in (2022, 2023, 2026):
        for award in ("adp_daily_living", "cdp_care", "NONE", "HOSP"):
            homes = []
            keys = []
            for (country, area) in AREAS[:-1]:
                for age in (40, 70):
                    for sk, sv in son_kinds.items():
                        if sk not in ("plain",) and (award in ("HOSP",)):
                            continue
                        app = {"age": {year: age}, "is_claimant_or_partner": {year: True}}
                        if award == "HOSP":
                            app["would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay"] = {year: True}
                        elif award != "NONE":
                            app[award] = {year: 4000}
                        son = {"age": {year: 40}}
                        son.update({k: {year: v} for k, v in sv.items()})
                        homes.append(dict(country=country, area=area, people={"app": app, "nd0": son},
                                          units={"one": ["app"], "u0": ["nd0"]}, ct=2000, share=False, awards=[]))
                        keys.append((SHORT[area], age, sk))
            s = build(homes, year)
            ctr = np.asarray(s.calculate("council_tax_reduction", year))
            cells = defaultdict(list)
            for k, v in zip(keys, ctr):
                cells[(k[0], k[1])].append(f"{v:.0f}")
            out.append(f"{year} {award} [{','.join(son_kinds) if award != 'HOSP' else 'plain'}]: " + "; ".join(f"{a}{g} {'/'.join(v)}" for (a, g), v in cells.items()))
    return out


def test_draw():
    pytest.fail("\n".join(check()))


def test_fixed():
    pytest.fail("\n".join(x[i:i + 380] for x in fixed() for i in range(0, len(x), 380)))
