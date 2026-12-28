"""Made-up homes for a reader's comparison of two versions. Not for the pull request."""

import base64
import json
import lzma
import random

R = {
    2015: 85.80, 2016: 85.80, 2017: 86.65, 2018: 89.25, 2019: 91.40, 2020: 92.95,
    2021: 93.40, 2022: 96.30, 2023: 106.00, 2024: 113.10, 2025: 115.00, 2026: 119.35,
    2027: 119.35, 2028: 119.35,
}  # fmt: skip
NATIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
WA = ["incapacity_benefit", "maternity_allowance", "jsa_contrib", "esa_contrib", "widowed_parents_allowance", "war_widows_pension"]
OUT = ["household_net_income", "pension_credit", "universal_credit", "housing_benefit", "council_tax_benefit",
       "income_support", "carers_allowance", "carer_support_payment", "tax_free_childcare", "winter_fuel_allowance",
       "working_tax_credit", "extended_childcare_entitlement"]


def homes():
    rng = random.Random(8191)
    out = []
    for i in range(12 * 4 * 14):
        kind, nation, year = i % 12, NATIONS[(i // 12) % 4], 2015 + (i // 48)
        rate = R[year]
        near = lambda: rng.choice([rate - 0.01, rate, rate + 0.01, rng.uniform(5, rate), rng.uniform(rate, 2 * rate)])
        # spans: per person, list of (name, weekly, first week, weeks)
        home = dict(i=i, year=year, nation=nation, kind=kind, rent=rng.choice([0, 3120, 5200]), units=[1])
        A = {"age": rng.randint(35, 59), "sda_reported": rng.choice([0.01, 1, 5000])}
        people, spans = [A], [[]]
        def add(k, name, weekly, first, weeks):
            weekly = round(weekly, 2)
            people[k][name] = round(people[k].get(name, 0) + weekly * weeks, 2)
            spans[k].append((name, weekly, first, weeks))
        if kind in (0, 1):  # one benefit over a random spell, weeks entered (0) or not (1)
            n = rng.choice([1, 13, 26, 39, 51, 52, rng.randint(1, 52)])
            name = WA[(i // 12) % 5] if kind == 0 else WA[(i // 12 + i // 48) % 6]
            add(0, name, near(), rng.randint(0, 52 - n), n)
            if kind == 0:
                A["sda_overlapping_benefit_weeks"] = n
        elif kind == 2:  # an old pension: basic comes off, additional doesn't
            A["age"] = 85
            b = min(near(), 107)
            A["basic_state_pension"] = round(round(b, 2) * 52, 2)
            A["additional_state_pension"] = rng.choice([0, 1040.0, 3000.0])
            spans[0].append(("state_pension", round(b, 2), 0, 52))
        elif kind == 3:  # a couple who both have the allowance
            people.append({"age": rng.randint(35, 59), "sda_reported": 1}); spans.append([])
            add(0, "incapacity_benefit", near(), 0, 52); add(1, "esa_contrib", near(), 0, 52)
        elif kind == 4:  # two families in a home, the other has the benefits
            people += [{"age": 72 if year < 2024 else 74, "state_pension_reported": 7000}, {"age": 40, "sda_reported": 1, "incapacity_benefit": 1000}]
            spans += [[], [("incapacity_benefit", 1000 / 52, 0, 52)]]
            home["units"] = [1, 1, 1]
        elif kind == 5:  # two benefits all year whose sum is at the limit, a penny below or above
            a, b = rng.sample(WA, 2); total = round(rate * 52, 2) + rng.choice([-0.01, 0, 0.01, -500, 500])
            x = round(rng.uniform(100, 3000), 2)
            A[a], A[b] = x, round(total - x, 2); spans[0] += [(a, x / 52, 0, 52), (b, round(total - x, 2) / 52, 0, 52)]
        elif kind == 6:  # a carer
            A["care_hours"] = 40; n = rng.choice([20, 52]); name = rng.choice(WA)
            add(0, name, near(), 0, n)
            A["war_widows_pension_weeks" if name == "war_widows_pension" else "sda_overlapping_benefit_weeks"] = n
        elif kind == 7:  # ESA until State Pension age, then the pension
            if year in (2015, 2016, 2017):
                k, dob, age = 6, (year - 65) * 10000 + 1006, 65
                A["gender"] = "MALE"
            else:
                k = rng.randint(1, 5) if year >= 2021 and year < 2026 else 0
                dob, age = (year - 66) * 10000 + (4 + k) * 100 + 6, 66
            if year in (2018, 2019, 2020, 2026, 2027, 2028) or k == 0:
                A.update(age=78 if year >= 2018 else 80); add(0, "state_pension_reported", rng.uniform(20, 100), 0, 52)
                if rng.random() < 0.5: add(0, "war_widows_pension", rng.uniform(5, 60), 0, 52)
            else:
                A.update(age=age, date_of_birth=dob); before = 52 * k / 12
                w = round(rng.uniform(60, 180), 2)
                A["state_pension_reported"] = round(w * (52 - before), 2); spans[0].append(("state_pension", w, before, 52 - before))
                e = rng.choice([0, 0, 40.0, 73.10]); A["esa_contrib"] = round(e * before, 2); spans[0].append(("esa_contrib", e, 0, before))
        elif kind == 8:  # zero, negative, none reported, weeks out of range
            c = (i // 12) % 7
            if c == 0: A["sda_reported"] = 0; add(0, "jsa_contrib", 50, 0, 52)
            if c == 1: A["sda_reported"] = -100; add(0, "esa_contrib", 50, 0, 52)
            if c == 2: A["esa_contrib"] = -3000; add(0, "jsa_contrib", 50, 0, 52)
            if c == 3: A["war_widows_pension"] = -900
            if c == 4: add(0, "incapacity_benefit", 60, 0, 52); A["sda_overlapping_benefit_weeks"] = 53
            if c == 5: A["sda_overlapping_benefit_weeks"] = 0; A["incapacity_benefit"] = 0
            if c == 6: A["iidb"] = 4000; A["afcs"] = 2000; A["pip_dl_category"] = "STANDARD"
        elif kind == 9:  # a war widow's pension for some weeks beside another all year or inside those weeks
            n = rng.choice([10, 26, 40]); add(0, "war_widows_pension", near(), 0, n); A["war_widows_pension_weeks"] = n
            if rng.random() < 0.5: add(0, "jsa_contrib", rng.uniform(5, 60), 0, 52)
            else: add(0, "incapacity_benefit", near(), 0, n); A["sda_overlapping_benefit_weeks"] = n
        elif kind == 10:  # partner earns, a child in childcare
            people += [{"age": 41, "employment_income": rng.choice([6000, 14000, 30000])}, {"age": 3, "childcare_expenses": 6000}]
            spans += [[], []]; home["units"] = [3]; add(0, rng.choice(["esa_contrib", "war_widows_pension", "incapacity_benefit"]), near(), 0, 52)
        else:  # a pensioner who earns and pays rent
            A.update(age=79, employment_income=rng.choice([0, 1560, 5200])); add(0, "state_pension_reported", rng.uniform(20, 100), 0, 52); home["rent"] = 5200
        if kind == 3: home["units"] = [2]
        home["people"], home["spans"] = people, spans
        out.append(home)
    return out


def law(home, k):
    """The allowance by hand: week by week, each benefit off the weekly rate."""
    p, rate = home["people"][k], R[home["year"]]
    if p.get("sda_reported", 0) <= 0:
        return 0
    cuts = sorted({0, 52, *[s[2] for s in home["spans"][k]], *[s[2] + s[3] for s in home["spans"][k]]})
    return sum((b - a) * max(rate - sum(w for _, w, f, n in home["spans"][k] if f <= a and b <= f + n + 1e-9), 0) for a, b in zip(cuts, cuts[1:]))


def test_reader_homes():
    import numpy as np
    import pytest

    from policyengine_uk import Simulation
    from policyengine_uk.system import system

    every, rows = homes(), {}
    # Homes with the pension's parts entered go in a simulation of their own: an
    # input entered for one person is nil for the others.
    for year, split in [(y, s) for y in range(2015, 2029) for s in (False, True)]:
        people, units, houses, index = {}, {}, {}, []
        for h in [h for h in every if h["year"] == year and (h["kind"] == 2) == split]:
            names = [f"p{h['i']}_{j}" for j in range(len(h["people"]))]
            for j, (n, q) in enumerate(zip(names, h["people"])):
                index.append((h["i"], j))
                people[n] = {k: {year: v} for k, v in q.items() if k in system.variables}
            at = 0
            for u, size in enumerate(h["units"]):
                units[f"b{h['i']}_{u}"] = {"members": names[at:at + size]}
                at += size
            houses[f"h{h['i']}"] = {"members": names, "region": {year: h["nation"]}, "rent": {year: h["rent"]}, "council_tax": {year: 1300}}
        sim = Simulation(situation={"people": people, "benunits": units, "households": houses})
        for (i, j), v in zip(index, np.asarray(sim.calculate("sda", year), dtype=float)):
            rows.setdefault(i, [[], []])[0].append(round(v * 100))
        for v in OUT:
            for name, x in zip(houses, np.asarray(sim.calculate(v, year, map_to="household"), dtype=float)):
                rows[int(name[1:])][1].append(round(x * 100))
    order = sorted(rows)
    columns = [[rows[i][0] for i in order]] + [[rows[i][1][k] for i in order] for k in range(len(OUT))]
    text = base64.b85encode(lzma.compress(json.dumps(columns, separators=(",", ":")).encode(), preset=9)).decode()
    text = text.encode().hex() if "\n" in text else text
    parts = [text[k:k + 380] for k in range(0, len(text), 380)]
    pytest.fail("\n".join([f"HOMES {len(order)} {len(parts)}"] + [f"Z{k:03d}:{x}" for k, x in enumerate(parts)]), pytrace=False)
