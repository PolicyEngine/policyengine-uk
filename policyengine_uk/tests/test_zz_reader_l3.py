"""Throwaway: made-up homes, the same file on several commits."""

import hashlib
import random

import numpy as np
import pytest

from policyengine_uk import Simulation

REGIONS = [
    "LONDON", "LONDON", "SOUTH_EAST", "NORTH_WEST", "EAST_OF_ENGLAND",
    "WALES", "SCOTLAND", "NORTHERN_IRELAND",
]
TENURES = [
    "OWNED_OUTRIGHT", "OWNED_OUTRIGHT", "OWNED_WITH_MORTGAGE",
    "OWNED_WITH_MORTGAGE", "RENT_PRIVATELY", "RENT_FROM_COUNCIL",
]
OUT = [
    "high_value_council_tax_surcharge", "council_tax", "household_tax",
    "gov_tax", "gov_balance", "household_net_income",
    "hbai_household_net_income", "household_benefits",
]
D = "gov.hmrc.council_tax.high_value_surcharge.deferral"
BAND = "has_council_tax_disabled_band_reduction"
CAT = "council_tax_liability_disregard_category"


def draw(seed, n, year, rich=False):
    r = random.Random(seed)
    homes = []
    for i in range(n):
        shape = r.choice(["single", "couple", "couple_child", "two_families", "student", "pensioners"])
        adults = {"single": 1, "couple": 2, "couple_child": 2, "two_families": 3, "student": 1, "pensioners": 2}[shape]
        people = []
        for a in range(adults):
            age = r.randint(67, 90) if shape == "pensioners" else r.randint(20, 80)
            p = {
                "age": age,
                "employment_income": r.choice([0, 0, 12_570, 17_500, 35_000, 35_000.01, 34_999.99, 60_000, 96_000, 150_000.55]),
                "self_employment_income": r.choice([0, 0, 0, 0, -5_000, 8_000]),
                "private_pension_income": r.choice([0, 0, 0, 9_000, 22_430]),
                "pip_dl": r.choice([0, 0, 0, 3_800, 8_500]),
            }
            if r.random() < 0.35:
                p[CAT] = r.choice(["UNKNOWN", "NOT_DISREGARDED", "SEVERELY_MENTALLY_IMPAIRED", "STUDENTS_ETC"])
            people.append(p)
        kids = [{"age": r.randint(0, 15)}] if shape == "couple_child" else []
        if kids and r.random() < 0.5:
            kids[0]["dla_sc"] = 6_500
        home = {
            "region": r.choice(REGIONS[:5] if rich else REGIONS),
            "tenure_type": r.choice(TENURES[:4] if rich else TENURES),
            "main_residence_value": r.choice(
                ([] if rich else [0, 250_000, 1_500_000, 2_000_000])
                + [2_300_000, 2_300_000, 2_900_000, 4_000_000, 7_000_000]),
            "savings": r.choice([0, 6_000, 16_000, 16_000.01, 60_000, 250_000]),
            "council_tax": r.choice([0, 1_800, 3_400]),
        }
        if r.random() < 0.4:
            home[BAND] = r.choice([True, False])
        homes.append((shape, people, kids, home))
    return homes


def build(homes, year):
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, (shape, people, kids, home) in enumerate(homes):
        names = []
        for j, p in enumerate(people + kids):
            nm = f"p{i:04d}_{j}"
            s["people"][nm] = {k: {year: v} for k, v in p.items()}
            names.append(nm)
        if shape == "two_families":
            s["benunits"][f"b{i:04d}_0"] = {"members": names[:2]}
            s["benunits"][f"b{i:04d}_1"] = {"members": names[2:]}
        else:
            s["benunits"][f"b{i:04d}_0"] = {"members": names}
        s["households"][f"h{i:04d}"] = {"members": names, **{k: {year: v} for k, v in home.items()}}
    return s


def severe(p):
    return p.get("pip_dl", 0) >= 6_000 or p.get("dla_sc", 0) >= 6_000


def by_hand(home, income, both=False, route=True, limit=35_000):
    """Owes, and passes one test. Capital is savings alone here."""
    shape, people, kids, h = home
    owner = h["tenure_type"].startswith("OWNED")
    english = h["region"] not in ("WALES", "SCOTLAND", "NORTHERN_IRELAND")
    disabled = h.get(BAND, False) or any(
        p.get(CAT, "UNKNOWN") == "SEVERELY_MENTALLY_IMPAIRED"
        or (p.get(CAT, "UNKNOWN") == "UNKNOWN" and severe(p))
        for p in people + kids)
    a, b = round(income * 100) <= limit * 100, round(h["savings"] * 100) <= 1_600_000
    means = (a and b) if both else (a or b)
    return owner and english and h["main_residence_value"] > 2_290_000 and (means or (route and disabled))


def income_by_hand(home, year):
    # The model cuts all pay by 0.16% from 2029, on main too.
    cut = 0.9984 if year >= 2029 else 1
    # Trading losses are not set against other income in the first pass: homes
    # with a loss are listed apart.
    return sum(p["employment_income"] * cut + max(0, p["self_employment_income"]) + p["private_pension_income"]
               for p in home[1])


def test_table():
    t = []
    for year in (2015, 2019, 2023, 2026, 2027, 2028, 2029, 2030):
        homes = draw(year * 7 + 3, 300, year)
        sim = Simulation(situation=build(homes, year))
        row = []
        for v in OUT:
            a = np.asarray(sim.calculate(v, year), dtype=np.float64)
            row.append(f"{a.sum():.2f}/{hashlib.sha256(a.tobytes()).hexdigest()[:6]}")
        t.append(f"{year} " + " ".join(row))
    has = "high_value_council_tax_surcharge_deferred" in sim.tax_benefit_system.variables
    if has:
        DEF = "high_value_council_tax_surcharge_deferred"
        for year in (2028, 2030):
            homes = draw(year * 11 + 1, 400, year, rich=True)
            sim = Simulation(situation=build(homes, year))
            d = np.asarray(sim.calculate(DEF, year), dtype=float)
            owed = np.asarray(sim.calculate("high_value_council_tax_surcharge_liability", year), dtype=float)
            ti = np.asarray(sim.calculate("total_income", year, map_to="household"), dtype=float)
            loss = [any(p["self_employment_income"] < 0 for p in h[1]) for h in homes]
            exp = np.array([by_hand(h, ti[i] if loss[i] else income_by_hand(h, year)) for i, h in enumerate(homes)])
            bad = [i for i in range(400) if (d[i] > 0) != exp[i] or (d[i] > 0 and d[i] != owed[i])]
            t.append(f"DEF {year} owe {(owed > 0).sum()} defer {(d > 0).sum()} total {d.sum():.2f} hash {hashlib.sha256(d.tobytes()).hexdigest()[:8]} wrong by hand {len(bad)}")
            t.append("  who defers " + hex(int("".join("01"[int(x > 0)] for x in d), 2)))
            for i in bad[:4]:
                t.append(f"  bad {i} {d[i]} {owed[i]} {exp[i]} {str(homes[i])[:300]}")
            # Reverse the order: the same homes must get the same answers.
            rev = Simulation(situation=build(homes[::-1], year))
            back = np.asarray(rev.calculate(DEF, year), dtype=float)[::-1]
            t.append(f"  reversed order: homes that differ {(back != d).sum()}")
            # Change the entries of every odd home; even homes must stand.
            r = random.Random(5)
            for entry in (True, False, None):
                mixed = []
                for i, (s, p, k, h) in enumerate(homes):
                    if i % 2:
                        h = {x: y for x, y in h.items() if x != BAND}
                        if entry is not None:
                            h[BAND] = entry
                        p = [{**q, CAT: r.choice(["NOT_DISREGARDED", "UNKNOWN", "STUDENTS_ETC"])} for q in p]
                    mixed.append((s, p, k, h))
                m = np.asarray(Simulation(situation=build(mixed, year)).calculate(DEF, year), dtype=float)
                t.append(f"  odd homes' band set to {entry}: even homes that differ {(m[::2] != d[::2]).sum()}, odd {(m[1::2] != d[1::2]).sum()}")
            # Each of 25 homes alone against itself in the run of 400.
            alone = sum(
                float(Simulation(situation=build([homes[i]], year)).calculate(DEF, year)[0]) != d[i]
                for i in range(0, 400, 16))
            t.append(f"  alone against together: {alone} of 25 differ")
            # Without any band entry at all, a False entry must change nothing.
            strip = [(s, p, k, {x: y for x, y in h.items() if not (x == BAND and y is False)}) for s, p, k, h in homes]
            z = np.asarray(Simulation(situation=build(strip, year)).calculate(DEF, year), dtype=float)
            t.append(f"  'no' entries left out: homes that differ {(z != d).sum()}")
            for both, route, limit in ((False, False, 35_000), (True, True, 50_000), (True, False, 35_000)):
                sw = Simulation(situation=build(homes, year), reform={
                    f"{D}.require_both_tests": {str(year): both}, f"{D}.disability_route": {str(year): route},
                    f"{D}.income.limit": {str(year): limit}, f"{D}.deduct_from_tax": {str(year): True}})
                q = np.asarray(sw.calculate(DEF, year), dtype=float)
                e = np.array([by_hand(h, ti[i] if loss[i] else income_by_hand(h, year), both, route, limit) for i, h in enumerate(homes)])
                off = max(np.abs(np.asarray(sw.calculate(v, year), dtype=float) - np.asarray(sim.calculate(v, year), dtype=float) - g * q).max()
                          for v, g in (("high_value_council_tax_surcharge", -1), ("household_tax", -1), ("gov_tax", -1), ("household_net_income", 1), ("household_benefits", 0)))
                t.append(f"  reform both={both} route={route} limit={limit}: defer {(q > 0).sum()} wrong {((q > 0) != e).sum()} largest slip in totals {off:.4f}")
    pytest.fail("\n" + "\n".join(t))
