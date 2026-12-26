import hashlib
import random

import numpy as np
import pytest

from policyengine_uk import Simulation

NATIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
AGES = [22, 40, 60, 65, 66, 67, 70, 75, 79, 80, 81, 88, 95]


def build(homes, year):
    people, bus, hhs = {}, {}, {}
    for h, units in enumerate(homes):
        members = []
        for u, unit in enumerate(units):
            names = [f"h{h}_{u}_{i}" for i in range(len(unit))]
            for n, p in zip(names, unit):
                people[n] = {k: {year: v} for k, v in p.items()}
            bus[f"b{h}_{u}"] = {"members": names}
            members += names
        hhs[f"h{h}"] = {"members": members, "region": {year: NATIONS[h % 4]}}
    return Simulation(situation={"people": people, "benunits": bus, "households": hhs})


def strand(sim, year):
    c = lambda v: np.asarray(sim.calculate(v, year, map_to="household"), dtype=float)
    return (
        c("cost_of_living_support_payment")
        - c("cost_of_living_means_tested_payment")
        - c("cost_of_living_disability_payment")
    )


def adult(r, age):
    p = {"age": age}
    if r.random() < 0.35:
        return p
    if age >= 66 and r.random() < 0.7:
        p["state_pension_reported"] = r.choice([0, 5_000, 9_000, 11_500])
    if r.random() < 0.5:
        p["private_pension_income"] = r.choice([0, 1, 3_000, 12_570, 30_000, 120_000])
    if r.random() < 0.2:
        p["employment_income"] = r.choice([0, 8_000, 35_000])
    if r.random() < 0.2:
        p["self_employment_income"] = r.choice([-20_000, -1, 0, 15_000])
    return p


def draw(r):
    units = []
    for _ in range(r.choice([1, 1, 2, 2, 3, 4])):
        a = r.choice(AGES)
        unit = [adult(r, a)]
        if r.random() < 0.45:
            unit.append(adult(r, max(20, a + r.choice([-9, -5, -1, 0, 1, 6]))))
        if a < 60 and r.random() < 0.4:
            unit += [{"age": r.choice([0, 9, 15])}]
        units.append(unit)
    return units


def entered(homes, awards, mode, r):
    out, i = [], 0
    for units in homes:
        n = sum(map(len, units))
        mine = awards[i : i + n]
        i += n
        paid = [k for k in range(n) if mine[k] > 0]
        if mode == "all":
            chosen = set(range(n))
        elif mode == "one":
            chosen = {r.choice(paid)} if paid else set()
        else:
            chosen = set(r.sample(paid, r.randint(1, len(paid)))) if paid else set()
        k, new = 0, []
        for unit in units:
            nu = []
            for p in unit:
                nu.append(dict(p, winter_fuel_payment=float(mine[k])) if k in chosen else p)
                k += 1
            new.append(nu)
        out.append(new)
    return out


SAME = ["winter_fuel_payment", "pension_credit", "universal_credit", "housing_benefit",
        "income_tax", "household_tax", "cost_of_living_means_tested_payment",
        "cost_of_living_disability_payment"]


def expected(sim, homes, year):
    """£300 on a full award, £150 on a shared one (SI 2022/813 reg 2)."""
    w = np.asarray(sim.calculate("winter_fuel_payment", year), float)
    age = np.asarray(sim.calculate("age", year), float)
    out, i = [], 0
    for units in homes:
        n = sum(map(len, units))
        a, g = w[i : i + n], age[i : i + n]
        i += n
        t = 0
        for k in range(n):
            if a[k] <= 0:
                continue
            others = [j for j in range(n) if j != k and a[j] > 0]
            half = a[k] in (100, 150) or (
                a[k] == 200 and g[k] >= 80 and any(g[j] < 80 for j in others)
            )
            t += 150 if half else 300
        out.append(t)
    return np.array(out, float), w


def test_drawn():
    lines = []
    for year in [2016, 2021, 2022, 2023, 2024, 2025]:
        r = random.Random(77_000 + (year == 2023))
        homes = [draw(r) for _ in range(300)]
        calc, rest = homes[:150], homes[150:]
        groups = {"calculated": (build(calc, year), None)}
        base = build(homes, year)
        law, awards = expected(base, homes, year)
        size = sum(sum(map(len, h)) for h in calc)
        for g, mode in enumerate(["all", "some", "one"]):
            part = rest[g * 50 : g * 50 + 50]
            start = size + sum(sum(map(len, h)) for h in rest[: g * 50])
            groups[mode] = (build(entered(part, awards[start:], mode, r), year), 150 + g * 50)
        for mode, (sim, start) in groups.items():
            s = strand(sim, year)
            net = np.asarray(sim.calculate("household_net_income", year), float) - s
            o = law[:150] if start is None else law[start : start + 50]
            if year not in (2022, 2023):
                o = o * 0
            main = 300.0 * (np.asarray(sim.calculate("winter_fuel_payment", year, map_to="household"), float) > 0)
            if year not in (2022, 2023):
                main *= 0
            h = hashlib.md5()
            for v in SAME:
                h.update(np.round(np.asarray(sim.calculate(v, year), float), 1).tobytes())
            h.update(np.round(net).tobytes())
            far = (abs(s - o) > abs(main - o) + 0.5).sum()
            lines.append(
                f"{year} {mode}: right={int((abs(s - o) < .5).sum())} further-than-300-once={int(far)} below-that={int((s < main - .5).sum())} max-up={np.max(s - main):.0f} same={h.hexdigest()[:10]}"
            )
            v = "".join("0123456789ABCDEFGHIJKLMNOP"[int(round(x / 150))] for x in s)
            lines.append(f"   strand/150 {v}")
    pytest.fail("\n".join(lines))


def P(age, **k):
    return {"age": age, "state_pension_reported": 9_000, "private_pension_income": 25_000, **k}


def C(age, **k):
    return {"age": age, **k}


W = "winter_fuel_payment"
E = "winter_fuel_payment_eligible"
CASES = {
    "couple 100 one only [300]": [[P(70, **{W: 100}), P(71)]],
    "couple 100+100 [300]": [[P(70, **{W: 100}), P(71, **{W: 100})]],
    "couple 82/85 150 one only [300]": [[P(82, **{W: 150}), P(85)]],
    "couple 82:200 one only, partner 70 [300]": [[P(82, **{W: 200}), P(70)]],
    "alone 100 [300 main, 150 care home]": [[P(70, **{W: 100})]],
    "alone 150": [[P(82, **{W: 150})]],
    "3 sharers 100+100+missing [450]": [[P(70, **{W: 100})], [P(70, **{W: 100})], [P(70)]],
    "hospital: PC 200 + PC 0 [300]": [[C(70, **{W: 200})], [C(75, **{W: 0})]],
    "hospital: no PC 200 + 0 [300]": [[P(70, **{W: 200})], [P(75, **{W: 0})]],
    "hospital: couple 200 + 0 [300]": [[P(70, **{W: 200}), P(75, **{W: 0})]],
    "prison: 82 300 + PC 0 [300]": [[P(82, **{W: 300})], [C(70, **{W: 0})]],
    "eligible: PC T + PC F [300]": [[C(70, **{E: True})], [C(75, **{E: False})]],
    "eligible: noPC T + noPC F [300]": [[P(70, **{E: True})], [P(75, **{E: False})]],
    "eligible: couple noPC T + F [300]": [[P(70, **{E: True}), P(75, **{E: False})]],
    "eligible: 82 T + 70 F [300]": [[P(82, **{E: True})], [P(70, **{E: False})]],
    "nil for the excluded one only": [[C(70)], [C(75, **{W: 0})]],
    "excluded, two others share 100+100+0 [300]": [[P(70, **{W: 100})], [P(71, **{W: 100})], [P(75, **{W: 0})]],
    "care home noPC 100 beside 200 [450]": [[P(70, **{W: 200})], [P(85, **{W: 100})]],
    "nothing entered, 2 PC, one in hospital [300]": [[C(70)], [C(75)]],
    "7 PC [2100]": [[C(70)]] * 7,
    "7 PC entered 100 [1050]": [[C(70, **{W: 100})]] * 7,
    "7, PC, one entered 100": [[C(70, **{W: 100})]] + [[C(70)]] * 6,
    "2 PC entered 100+100 [300]": [[C(70, **{W: 100})]] * 2,
    "full 200 + 100, no benefit (contradiction)": [[P(70, **{W: 200})], [P(70, **{W: 100})]],
}


def test_cases():
    lines = []
    for name, units in CASES.items():
        row = []
        for year in (2022, 2023):
            sim = build([units] * 4, year)
            s = strand(sim, year)
            row.append(f"{year}: {s[0]:.0f}{'' if np.ptp(s) < .01 else ' NATIONS DIFFER ' + str(s)}")
        lines.append(f"{name} | " + " | ".join(row))
    pytest.fail("\n".join(lines))
