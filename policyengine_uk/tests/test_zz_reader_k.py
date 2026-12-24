"""Throwaway reader table: drawn made-up homes against rates typed from the Act and Annex A. Not for merging."""
import datetime as dt
import hashlib
import random
from collections import defaultdict

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.model_api import Scenario

# year: standard, supplement, small, large, first licence (0, 1-50, ...), 2001-2017 bands A to M
LAW = {
    2024: (190, 410, 210, 345, [0, 10, 30, 135, 175, 195, 220, 270, 680, 1095, 1650, 2340, 2745], [0, 20, 35, 160, 190, 210, 255, 305, 335, 385, 415, 710, 735]),
    2025: (195, 425, 220, 360, [10, 110, 130, 270, 350, 390, 440, 540, 1360, 2190, 3300, 4680, 5490], [20, 20, 35, 165, 195, 215, 265, 315, 345, 395, 430, 735, 760]),
    2026: (200, 440, 230, 375, [10, 115, 135, 280, 365, 405, 455, 560, 1410, 2270, 3420, 4850, 5690], [20, 20, 35, 170, 200, 225, 275, 325, 360, 410, 445, 760, 790]),
    2027: (210, 460, 240, 390, [10, 120, 140, 295, 380, 425, 475, 585, 1475, 2375, 3575, 5070, 5950], [20, 20, 35, 180, 210, 235, 290, 340, 375, 430, 465, 795, 825]),
}
NEW = [0, 50, 75, 90, 100, 110, 130, 150, 170, 190, 225, 255]
OLD = [100, 110, 120, 130, 140, 150, 165, 175, 185, 200, 225, 255]
D = dt.date


def band(x, limits):
    return sum(x > m for m in limits)


def hand(c, y, rates):
    """Duty and kind of car, by hand from Schedule 1. y sets the licence year, rates the rate year."""
    if y < 2024 or c is None or c["reg"] >= D(y + 1, 4, 1):
        return 0, "none"
    if c["exempt"]:
        return 0, "exempt"
    std, sup, small, large, first, grad = LAW[rates]
    ev, alt = c["fuel"] == "ELECTRIC", 10 * (c["fuel"] == "ALTERNATIVE_FUEL" and y == 2024)
    if ev and y == 2024:
        return 0, "exempt"
    co2 = 0 if ev else max(c["co2"], 0)
    r = c["reg"]
    if r >= D(2017, 4, 1):
        n = y - (r.year if (r.month, r.day) >= (4, 1) else r.year - 1)
        if n == 0:
            i = band(co2, NEW)
            if c["fuel"] == "DIESEL_NON_RDE2" and co2 > 0:
                i = min(i + 1, 12)
            return max(first[i] - alt, 0), "new " + ("ev" if ev else "dies" if c["fuel"] == "DIESEL_NON_RDE2" else "oth") + f" b{band(co2, NEW)}"
        limit = 50000 if ev and y >= 2026 else 40000
        extra = c["price"] > limit and n <= 5 and (not ev or r >= D(2025, 4, 1))
        return std - alt + sup * extra, "later+sup" if extra else "later"
    if r >= D(2001, 3, 1):
        if r < D(2006, 3, 23):
            co2 = min(co2, 225)
        b = band(co2, OLD)
        return max(grad[b] - alt, 0), "2001-17 " + "ABCDEFGHIJKLM"[b]
    return (small, "pre01 small") if ev or c["cc"] <= 1549 else (large, "pre01 large")


REGS = [D(1975, 1, 1), D(1999, 6, 1), D(2001, 2, 28), D(2001, 3, 1), D(2006, 3, 22), D(2006, 3, 23), D(2010, 6, 1), D(2017, 3, 31), D(2017, 4, 1), D(2020, 5, 1), D(2021, 3, 31), D(2021, 4, 1), D(2022, 3, 31), D(2022, 4, 1), D(2023, 3, 31), D(2024, 6, 1), D(2025, 3, 31), D(2025, 4, 1), D(2026, 5, 1), D(2027, 3, 31), D(2027, 4, 1), D(2027, 5, 1), D(2028, 3, 31), D(2028, 4, 1), D(2029, 7, 1), D(2030, 9, 1)]
CO2 = [-5, 0, 1, 49.5, 50, 50.5] + sorted({m + d for m in NEW[1:] + OLD for d in (0, 1)}) + [400]
FUEL = ["PETROL", "DIESEL_RDE2", "DIESEL_NON_RDE2", "ALTERNATIVE_FUEL", "ELECTRIC"]
REGION = ["LONDON", "NORTH_EAST", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]


def homes(n=1500, seed=3392):
    q = random.Random(seed)
    out = []
    for _ in range(n):
        shape = q.choice([(1,), (2,), (1, 1), (2, 1), (2, 2)])  # adults in each family
        cars = [[None if q.random() < 0.15 else dict(reg=q.choice(REGS), co2=q.choice(CO2), fuel=q.choice(FUEL), price=q.choice([-1, 0, 39999, 40000, 40001, 49999, 50000, 50001, 90000]), cc=q.choice([-1, 0, 1549, 1550, 3000]), exempt=q.random() < 0.05) for _ in range(k)] for k in shape]
        out.append(dict(cars=cars, region=q.choice(REGION), pay=[[q.choice([0, 0, 12000, 30000, 130000]) for _ in range(k)] for k in shape], kids=q.choice([0, 0, 1, 2])))
    return out


def build(hs, y, **kw):
    P, B, H = {}, {}, {}
    for i, h in enumerate(hs):
        hm = []
        for j, (cars, pay) in enumerate(zip(h["cars"], h["pay"])):
            bm = []
            for k, (c, w) in enumerate(zip(cars, pay)):
                n = f"a{i}_{j}_{k}"
                P[n] = {"age": {y: 40}, "employment_income": {y: w}}
                if c:
                    P[n].update(car_first_registration_date={y: str(c["reg"])}, car_co2_emissions={y: c["co2"]}, car_fuel_type={y: c["fuel"]}, car_list_price={y: c["price"]}, car_engine_size={y: c["cc"]}, car_is_ved_exempt={y: c["exempt"]})
                bm.append(n)
            if j == 0:
                for k in range(h["kids"]):
                    P[f"k{i}_{k}"] = {"age": {y: 6}}
                    bm.append(f"k{i}_{k}")
            B[f"b{i}_{j}"] = {"members": bm}
            hm += bm
        H[f"h{i}"] = {"members": hm, "region": {y: h["region"]}}
    return Simulation(situation={"people": P, "benunits": B, "households": H}, **kw)


def sha(x):
    return hashlib.sha256(np.round(np.asarray(x, float), 0).astype("int64").tobytes()).hexdigest()[:8]


def test_table():
    hs = homes()
    T = []
    for y in [2015, 2017, 2020, 2023, 2024, 2025, 2026, 2027, 2028, 2030]:
        s = build(hs, y)
        ved = np.asarray(s.calculate("vehicle_excise_duty", y))
        net = np.asarray(s.calculate("household_net_income", y))
        gov = np.asarray(s.calculate("gov_tax", y))
        ry = min(max(y, 2024), 2027)
        flat = [[c for f in h["cars"] for c in f] for h in hs]
        want = np.array([sum(hand(c, y, ry)[0] for c in cs) for cs in flat])
        held = np.array([sum(hand(c, y, min(ry, 2026))[0] for c in cs) for cs in flat])
        T.append(f"{y} ved {sha(ved)} sum {ved.sum():.0f} | off Annex/Act {int((abs(ved-want)>.01).sum())} off 2026-held {int((abs(ved-held)>.01).sum())} | net {sha(net)} net+ved {sha(net+ved)} gov-ved {sha(gov-ved)} min ved {ved.min():.0f}")
        if y == 2027:
            car = np.asarray(s.calculate("car_vehicle_excise_duty", y))
            keys = list(s.populations["person"].ids) if hasattr(s, "populations") else None
            i = 0
            kinds, up = defaultdict(lambda: [0, set(), set()]), defaultdict(lambda: [0, 0, 0])
            for h, cs in zip(hs, flat):
                pos = i
                for j, f in enumerate(h["cars"]):
                    for c in f:
                        w, kd = hand(c, y, 2027)
                        o, _ = hand(c, y, 2026)
                        kinds[kd][0] += 1
                        kinds[kd][1].add((o, w))
                        kinds[kd][2].add(round(float(car[pos])))
                        pos += 1
                    if j == 0:
                        pos += h["kids"]
                i = pos
            for h, v, o in zip(hs, ved, held):
                u = up[h["region"]]
                u[0] += 1; u[1] += v > o + .01; u[2] += v < o - .01
            for kd in sorted(kinds):
                n, a, b = kinds[kd]
                T.append(f"   {kd}: {n} cars, hand 2026->2027 rates {sorted(a)}, model {sorted(b)}")
            T.append("   homes by region [all, above 2026-held, below]: " + str(dict(up)))
    sub = hs[:300]
    flat = [[c for f in h["cars"] for c in f] for h in sub]
    for name, ch in {"std 300 in 2027": {"gov.dft.vehicle_excise_duty.standard_rate": {2027: 300}}, "sup 0 from 2026": {"gov.dft.vehicle_excise_duty.expensive_car_supplement": {"2026-01-01.2035-12-31": 0}}}.items():
        b = build(sub, 2027).calculate("vehicle_excise_duty", 2027)
        r = build(sub, 2027, scenario=Scenario(parameter_changes=ch)).calculate("vehicle_excise_duty", 2027)
        ks = [[hand(c, 2027, 2027)[1] for c in cs] for cs in flat]
        nl, ns = sum(k.count("later") + k.count("later+sup") for k in ks), sum(k.count("later+sup") for k in ks)
        T.append(f"reform {name}: base {b.sum():.0f} reform {r.sum():.0f} change {r.sum()-b.sum():.0f}; later cars {nl}, with supplement {ns}")
    s = build(hs[:2], 2027)
    p = s.tax_benefit_system.parameters.gov.dft.vehicle_excise_duty
    for d in ("2026-04-05", "2026-12-31", "2027-01-01", "2027-03-31", "2027-04-01", "2028-01-01", "2035-01-01"):
        T.append(f"rate on {d}: {p.standard_rate(d)} {p.expensive_car_supplement(d)}")
    pytest.fail("\n" + "\n".join(T))
