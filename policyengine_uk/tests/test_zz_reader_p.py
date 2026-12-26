import hashlib
import random
import traceback
from collections import Counter

import numpy as np
import pytest

from policyengine_uk import Simulation

NATIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "NORTH_WEST"]
PP = "gov.treasury.cost_of_living_support.pensioners"
WF = "gov.dwp.winter_fuel_payment"


def build(homes, year, reform=None):
    people, bus, hhs = {}, {}, {}
    for h, home in enumerate(homes):
        members = []
        for u, unit in enumerate(home["units"]):
            names = [f"h{h}_{u}_{i}" for i in range(len(unit))]
            for n, p in zip(names, unit):
                people[n] = {k: {year: v} for k, v in p.items()}
            bus[f"b{h}_{u}"] = {"members": names}
            members += names
        hhs[f"h{h}"] = {
            "members": members,
            "region": {year: home.get("region", "LONDON")},
            **{k: {year: v} for k, v in home.get("facts", {}).items()},
        }
    return Simulation(
        situation={"people": people, "benunits": bus, "households": hhs}, reform=reform
    )


def strand(sim, year):
    c = lambda v: np.asarray(sim.calculate(v, year, map_to="household"), dtype=float)
    return (
        c("cost_of_living_support_payment")
        - c("cost_of_living_means_tested_payment")
        - c("cost_of_living_disability_payment")
    )


def each(sim, year):
    try:
        return np.asarray(sim.calculate("cost_of_living_pensioner_payment", year), float)
    except Exception as e:
        return None


def adult(r, age):
    p = {"age": age}
    k = r.random()
    if k < 0.3:
        return p
    if k < 0.6:
        p["state_pension_reported"] = r.choice([0, 5_000, 9_000, 11_500])
    if r.random() < 0.4:
        p["private_pension_income"] = r.choice([0, 1, 3_000, 12_570, 30_000, 120_000])
    if r.random() < 0.25:
        p["employment_income"] = r.choice([0, 8_000, 35_000])
    if r.random() < 0.2:
        p["self_employment_income"] = r.choice([-20_000, -1, 0, 15_000])
    if r.random() < 0.2:
        p["savings_interest_income"] = r.choice([0, 100, 4_000])
    if r.random() < 0.15:
        p["pip_dl_category"] = "STANDARD"
    if r.random() < 0.12:
        p["esa_income_reported"] = 4_000
    if r.random() < 0.08:
        p["jsa_income_reported"] = 3_500
    if r.random() < 0.1:
        p["pension_credit_reported"] = 2_000
    return p


AGES = [22, 35, 50, 59, 64, 65, 66, 67, 70, 75, 79, 80, 81, 88, 95]


def draw(r, i):
    units = []
    for _ in range(r.choice([1, 1, 1, 2, 2, 3])):
        a = r.choice(AGES)
        unit = [adult(r, a)]
        if r.random() < 0.5:
            unit.append(adult(r, max(20, a + r.choice([-9, -5, -1, 0, 1, 6]))))
        if a < 60 and r.random() < 0.4:
            unit += [{"age": r.choice([0, 4, 9, 15])}]
        units.append(unit)
    facts = {}
    if r.random() < 0.3:
        facts = {"savings": r.choice([0, 9_999, 10_000, 10_500, 16_001])}
    return {"units": units, "region": NATIONS[i % 5], "facts": facts}


# base amount -> amount as raised by SI 2022/813 and SI 2023/549 reg 2
def law(homes, year, on):
    """base and raised for each home: SI 2000/729 regs 2, 3 (pension age 66)."""
    out, i = [], 0
    for home in homes:
        rows = []
        for u, unit in enumerate(home["units"]):
            ad = [k for k, p in enumerate(unit) if p["age"] >= 18][:2]
            for k, p in enumerate(unit):
                partner = [q for q in ad if q != k][0] if k in ad and len(ad) == 2 else None
                rows.append((i + k, p["age"], None if partner is None else i + partner,
                             None if partner is None else unit[partner]["age"]))
            i += len(unit)
        rec = []
        for me, age, q, qage in rows:
            if age < 66:
                continue
            if q is not None and qage >= 66 and on[q] and not (on[me] and me < q):
                continue
            rec.append((me, age, qage))
        base = up = 0
        for me, age, qage in rec:
            others = [a for m, a, _ in rec if m != me]
            if on[me] or not others:
                b = 300 if age >= 80 or (qage or 0) >= 80 else 200
                b, n = (b, {200: 500, 300: 600}[b])
            elif age >= 80:
                b, n = (150, 300) if max(others) >= 80 else (200, 350)
            else:
                b, n = 100, 250
            base += b
            up += n
        out.append((base, up))
    return np.array(out, float)


SAME = ["winter_fuel_payment", "pension_age_winter_heating_payment", "pension_credit",
        "universal_credit", "housing_benefit", "income_tax", "household_tax",
        "council_tax_reduction", "cost_of_living_means_tested_payment",
        "cost_of_living_disability_payment", "is_on_winter_fuel_payment_relevant_benefit"]


def digest(sim, names, year):
    h = hashlib.md5()
    for v in names:
        a = np.asarray(sim.calculate(v, year), float)
        h.update(np.round(a, 1).tobytes())
    return h.hexdigest()[:10]


def test_drawn():
    lines = []
    for year in [2015, 2018, 2021, 2022, 2023, 2024, 2025, 2026, 2028, 2030]:
        r = random.Random(9_000 + year % 2)
        homes = [draw(r, i) for i in range(400)]
        sim = build(homes, year)
        s = strand(sim, year)
        wf = np.asarray(sim.calculate("winter_fuel_allowance", year), float)
        net = np.asarray(sim.calculate("household_net_income", year), float)
        ben = np.asarray(sim.calculate("household_benefits", year), float)
        ch = s - (300 * (wf > 0) if year in (2022, 2023) else 0)
        line = (f"{year} strand={s.sum():.0f} same={digest(sim, SAME, year)} "
                f"net-strand={hashlib.md5(np.round(net - s, 0).tobytes()).hexdigest()[:8]} "
                f"ben-strand={hashlib.md5(np.round(ben - s, 0).tobytes()).hexdigest()[:8]} "
                f"change={sorted(Counter(np.round(ch).astype(int).tolist()).items())}")
        if year in (2022, 2023):
            on = sum(np.asarray(sim.calculate(v, year)) > 0 for v in
                     ["is_on_pension_credit", "is_on_income_based_jsa", "is_on_income_related_esa"])
            o = law(homes, year, on)
            bad_base = np.where(abs(o[:, 0] - wf) > 0.5)[0]
            bad = np.where(abs(o[:, 1] - o[:, 0] - s) > 0.5)[0]
            line += (f" LAW base-off={len(bad_base)} strand-off={len(bad)} "
                     f"strand-off-where-base-ok={len(set(bad) - set(bad_base))}")
            for b in list(bad_base)[:3] + list(bad)[:2]:
                line += (f"\n   home {b}: law {o[b]} wf {wf[b]} strand {s[b]} "
                         f"{[[p['age'] for p in u] for u in homes[b]['units']]}")
            e = each(sim, year)
            if e is not None:
                hh = np.concatenate([[k] * sum(map(len, x["units"])) for k, x in enumerate(homes)])
                line += f"\n   persons-sum-off={int((abs(np.bincount(hh, e) - s) > .01).sum())} values={sorted(Counter(e.tolist()).items())}"
        lines.append(line)
    pytest.fail("\n".join(lines))


def P(age, wf=None, **k):
    d = {"age": age, "private_pension_income": 25_000, **k}
    if wf is not None:
        d["winter_fuel_payment"] = wf
    return d


def C(age, wf=None, **k):
    d = {"age": age, **k}
    if wf is not None:
        d["winter_fuel_payment"] = wf
    return d


A = "winter_fuel_allowance"
CASES = {
    "alone, 100 entered (care home amount)": ([[P(70, 100)]], {}),
    "alone 82, 150 entered": ([[P(82, 150)]], {}),
    "alone, 200 entered": ([[P(70, 200)]], {}),
    "couple, 100 entered for one only": ([[P(70, 100), P(71)]], {}),
    "couple 100+100": ([[P(70, 100), P(71, 100)]], {}),
    "couple on PC 200+0": ([[C(70, 200), C(71, 0)]], {}),
    "under 80, 300 (partner 82 on PC)": ([[C(70, 300), C(82, 0)]], {}),
    "two singles 200+200": ([[P(70, 200)], [P(70, 200)]], {}),
    "82:200 with 70:100": ([[P(82, 200)], [P(70, 100)]], {}),
    "82:300 with 70:200, both PC": ([[C(82, 300)], [C(70, 200)]], {}),
    "82:300 PC with 70:100 not": ([[C(82, 300)], [P(70, 100)]], {}),
    "82:150 with 85:150": ([[P(82, 150)], [P(85, 150)]], {}),
    "82:200 with 70:200 PC": ([[P(82, 200)], [C(70, 200)]], {}),
    "turns 80 on 1 Oct 2022: 100, with 70:100": (
        [[P(80, 100, date_of_birth=19421001)], [P(70, 100)]], {}),
    "turns 80 on 1 Oct 2022: 200 PC, with 70:100": (
        [[C(80, 200, date_of_birth=19421001)], [P(70, 100)]], {}),
    "negative entry -100": ([[P(70, -100)]], {}),
    "odd entries 137+137": ([[P(70, 137)], [P(70, 137)]], {}),
    "working-age, 200 entered": ([[{"age": 40, "winter_fuel_payment": 200}]], {}),
    "allowance 100": ([[P(70)]], {A: 100}),
    "allowance 200 couple": ([[P(70), P(70)]], {A: 200}),
    "allowance 400 two PC": ([[C(70)], [C(70)]], {A: 400}),
    "allowance 0": ([[C(70)], [C(70)]], {A: 0}),
    "allowance -50": ([[P(70)]], {A: -50}),
    "allowance 0.01": ([[P(70)]], {A: 0.01}),
    "allowance 400 + persons 200+200": ([[C(70, 200)], [C(70, 200)]], {A: 400}),
    "allowance 200 + persons 100+100": ([[P(70, 100)], [P(70, 100)]], {A: 200}),
    "allowance 200 + persons 0+0": ([[P(70, 0)], [P(70, 0)]], {A: 200}),
    "allowance 0 + persons 200": ([[P(70, 200)]], {A: 0}),
    "no entry: couple": ([[P(70), P(71)]], {}),
    "no entry: two singles PC": ([[C(70)], [C(70)]], {}),
    "no entry: PC couple + pensioner lodger": ([[C(70), C(71)], [P(70)]], {}),
    "no entry: three sharers one 80+": ([[P(82)], [P(70)], [P(70)]], {}),
    "no entry: four on PC": ([[C(70)], [C(82)], [C(75)], [C(90)]], {}),
    "no entry: 65 on UC with 70": ([[C(65)], [P(70)]], {}),
    "receipt switched off by input": ([[C(70, is_on_winter_fuel_payment_relevant_benefit=False)],
                                      [C(70, is_on_winter_fuel_payment_relevant_benefit=False)]], {}),
}


def show(sim, year):
    try:
        s = strand(sim, year)
        e = each(sim, year)
        return f"{np.round(s, 2).tolist()} each={None if e is None else np.round(e, 2).tolist()}"
    except Exception as x:
        return "ERROR " + repr(x)[:150]


def test_entries():
    lines = []
    for name, (units, facts) in CASES.items():
        out = []
        for year in (2022, 2023):
            out.append(show(build([{"units": units, "facts": facts, "region": NATIONS[len(name) % 4]}], year), year))
        lines.append(f"{name}: {out[0]}" + ("" if out[0] == out[1] else f" | 2023 {out[1]}"))
    two = [
        ("A persons 100+100, B two PC no entry", [[[P(70, 100)], [P(70, 100)]], [[C(70)], [C(70)]]], [{}, {}]),
        ("A allowance 200, B two PC no entry", [[[P(70)]], [[C(70)], [C(70)]]], [{A: 200}, {}]),
        ("A allowance 200, B persons 200+200", [[[P(70)]], [[C(70, 200)], [C(70, 200)]]], [{A: 200}, {}]),
        ("A allowance 200 + person 200, B allowance 400", [[[P(70, 200)]], [[C(70)], [C(70)]]], [{A: 200}, {A: 400}]),
        ("A pers 100 of couple, B allowance 200", [[[P(70, 100), P(70, 100)]], [[C(70)]]], [{}, {A: 200}]),
    ]
    for name, hs, fs in two:
        lines.append("TWO HOMES " + name + ": " + show(build([{"units": h, "facts": f} for h, f in zip(hs, fs)], 2022), 2022))
    pytest.fail("\n".join(lines))


def test_reforms_and_state():
    lines = []
    homes = [
        {"units": [[C(70)], [C(82)]], "region": "WALES"},
        {"units": [[P(70), P(71)]], "region": "SCOTLAND"},
        {"units": [[P(82)], [P(70)]], "region": "NORTHERN_IRELAND"},
        {"units": [[P(40)]]},
        {"units": [[P(67, state_pension_reported=9_000)]]},
    ]
    def run(label, year, reform):
        try:
            lines.append(f"{label} {year}: " + show(build(homes, year, reform), year))
        except Exception as x:
            lines.append(f"{label} {year}: BUILD ERROR {x!r}"[:300])
    run("baseline", 2022, None)
    for y in (2016, 2021, 2024, 2026):
        run("amount 300", y, {f"{PP}.amount": {str(y): 300}})
    run("amount 1000", 2023, {f"{PP}.amount": {"2023": 1000}})
    run("amount 0", 2022, {f"{PP}.amount": {"2022": 0}})
    run("amount -300", 2022, {f"{PP}.amount": {"2022": -300}})
    run("WFP needs benefit", 2022, {f"{WF}.eligibility.require_benefits": {"2022": True}})
    run("higher age 70", 2022, {f"{WF}.eligibility.higher_age_requirement": {"2022": 70}})
    run("WFP lower 0", 2022, {f"{WF}.amount.lower": {"2022": 0}})
    run("WFP all double", 2022, {f"{WF}.amount.{k}": {"2022": v} for k, v in dict(
        lower=400, higher=600, lower_shared=200, higher_shared_with_under_80=400, higher_shared_with_80_or_over=300).items()})
    run("WFP all 0", 2022, {f"{WF}.amount.{k}": {"2022": 0} for k in (
        "lower", "higher", "lower_shared", "higher_shared_with_under_80", "higher_shared_with_80_or_over")})
    run("qualifying benefits = pension_credit", 2022, {f"{PP}.qualifying_benefits": {"2022": ["pension_credit"]}})
    run("qualifying benefits = state_pension", 2022, {f"{PP}.qualifying_benefits": {"2022": ["state_pension"]}})

    from policyengine_core.reforms import Reform

    for v in ("winter_fuel_payment", "winter_fuel_allowance"):
        class R(Reform):
            def apply(self):
                self.neutralize_variable(v)
        run(f"neutralize {v}", 2022, R)
    # state: order of calculation, clones, branches, later inputs
    sim = build(homes, 2022)
    for v in ("winter_fuel_payment", "winter_fuel_allowance"):
        sim.calculate(v, 2022)
    lines.append("payment calculated first: " + show(sim, 2022))
    lines.append("clone: " + show(sim.clone(), 2022))
    lines.append("branch: " + show(sim.get_branch("zz"), 2022))
    sim = build(homes, 2022)
    show(sim, 2022)
    b = sim.get_branch("yy")
    try:
        b.set_input("winter_fuel_payment", 2022, np.array([100, 100, 100, 100, 200, 100, 0, 200.0]))
        for v in ("winter_fuel_allowance", "cost_of_living_pensioner_payment", "cost_of_living_support_payment"):
            try:
                b.delete_arrays(v, 2022)
            except Exception:
                pass
        lines.append("branch with later input: " + show(b, 2022))
    except Exception as x:
        lines.append("branch with later input: " + repr(x)[:200])
    lines.append("parent afterwards: " + show(sim, 2022))
    for y in (2015, 2021, 2024, 2030):
        sim = build(homes, y)
        n0 = len(sim.get_known_variables())
        sim.calculate("cost_of_living_support_payment", y)
        lines.append(f"known variables {y}: {n0}->{len(sim.get_known_variables())}")
    # several years in one simulation; carried values
    sit = {"people": {"a": {"age": {2022: 70, 2023: 71, 2024: 72}, "winter_fuel_payment": {2022: 100}},
                      "b": {"age": {2022: 70, 2023: 71, 2024: 72}, "winter_fuel_payment": {2022: 100}}},
           "benunits": {"x": {"members": ["a"]}, "y": {"members": ["b"]}},
           "households": {"h": {"members": ["a", "b"]}}}
    sim = Simulation(situation=sit)
    for y in (2022, 2023, 2024):
        lines.append(f"entered for 2022 only, {y}: " + show(sim, y))
    pytest.fail("\n".join(lines))
