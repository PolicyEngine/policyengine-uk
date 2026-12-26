"""Throwaway comparison tables for a reading of #3611. Fails on purpose."""

import hashlib
import random

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.system import system

KNOWN = system.variables
OUT = "extended_childcare_entitlement_per_child"
ANSWER = "foster_parent_work_agreed_for_free_hours"
F = {"is_foster_parent": True}
NO = {ANSWER: False}
YES = {ANSWER: True}
UN = {"uc_limited_capability_for_WRA": True}
CA = {"receives_carers_allowance": True}
LEAVE = {"tax_free_childcare_qualifying_temporary_absence": True}
START = {"tax_free_childcare_self_employment_start_up_period": True}
FC = {
    "is_looked_after_by_local_authority": True,
    "foster_child_work_agreed_for_free_hours": True,
}


def se(x):
    return {"self_employment_income": x}


def ad(pay=0, *facts):
    d = {"age": 35, "employment_income": pay, "is_parent": True}
    for f in facts:
        d.update(f)
    return d


def kid(year, kind, *facts):
    born = {
        "3": (year - 3) * 10000 + 115,
        "2": (year - 2) * 10000 + 115,
        "1": (year - 1) * 10000 + 615,
        "0": (year - 1) * 10000 + 1115,
    }[kind]
    d = {"age": int(kind), "date_of_birth": born}
    for f in facts:
        d.update(f)
    return d


def build(year, families, regions=None):
    people, bu, hh = {}, {}, {}
    for f, fam in enumerate(families):
        m = [f"p{f}_{i}" for i in range(len(fam))]
        for n, d in zip(m, fam):
            people[n] = {k: {year: v} for k, v in d.items() if k in KNOWN}
        bu[f"b{f}"] = {"members": m}
        hh[f"h{f}"] = {
            "members": m,
            "region": {year: regions[f] if regions else "LONDON"},
        }
    return Simulation(situation={"people": people, "benunits": bu, "households": hh})


def award(year, families, regions=None):
    v = iter(build(year, families, regions).calculate(OUT, year))
    return [[round(float(next(v)), 2) for _ in fam] for fam in families]


def rows(y):
    B = {"employment_income": 0}
    return [
        ("lone SE25k no", [ad(0, F, se(25000), NO)]),
        ("lone SE25k omitted", [ad(0, F, se(25000))]),
        ("lone SE25k yes", [ad(0, F, se(25000), YES)]),
        ("lone EMP25k no", [ad(25000, F, NO)]),
        ("lone MISC25k no", [ad(0, F, {"miscellaneous_income": 25000}, NO)]),
        ("lone MISC25k omitted", [ad(0, F, {"miscellaneous_income": 25000})]),
        ("lone SE25k+hours no", [ad(0, F, se(25000), {"hours_worked": 1800}, NO)]),
        ("lone SE1000 no", [ad(0, F, se(1000), NO)]),
        ("lone SE1000 omitted", [ad(0, F, se(1000))]),
        ("lone SE0 startup no", [ad(0, F, START, NO)]),
        ("lone SE-500 startup no", [ad(0, F, se(-500), START, NO)]),
        ("lone SE1000 startup no", [ad(0, F, se(1000), START, NO)]),
        ("lone SE25k leave no", [ad(0, F, se(25000), LEAVE, NO)]),
        ("lone SE25k UNABLE no", [ad(0, F, se(25000), UN, NO)]),
        ("SE25k no + 30k", [ad(0, F, se(25000), NO), ad(30000)]),
        ("SE25k omitted + 30k", [ad(0, F, se(25000)), ad(30000)]),
        ("SE25k yes + 30k", [ad(0, F, se(25000), YES), ad(30000)]),
        ("SE25k UNABLE no + 30k", [ad(0, F, se(25000), UN, NO), ad(30000)]),
        ("SE25k no + UNABLE", [ad(0, F, se(25000), NO), ad(0, UN)]),
        ("SE25k no + UNABLE no", [ad(0, F, se(25000), NO), ad(0, UN, NO)]),
        ("SE25k no + UNABLE ended10k", [ad(0, F, se(25000), NO), ad(10000, UN)]),
        ("SE25k no + UNABLE ended10k no", [ad(0, F, se(25000), NO), ad(10000, UN, NO)]),
        ("SE25k no + CA ended10k no", [ad(0, F, se(25000), NO), ad(10000, CA, NO)]),
        ("SE25k no + CA volunteer no", [ad(0, F, se(25000), NO), ad(0, CA, {"hours_worked": 200}, NO)]),
        ("SE25k no + CA", [ad(0, F, se(25000), NO), ad(0, CA)]),
        ("SE25k no + ended30k no", [ad(0, F, se(25000), NO), ad(30000, NO)]),
        ("SE25k no + ended30k", [ad(0, F, se(25000), NO), ad(30000)]),
        ("SE25k no + F SE25k no", [ad(0, F, se(25000), NO), ad(0, F, se(25000), NO)]),
        ("SE25k no + F 30k", [ad(0, F, se(25000), NO), ad(30000, F)]),
        ("SE25k no + F SE0 no", [ad(0, F, se(25000), NO), ad(0, F, NO)]),
        ("SE25k no + F UNABLE no", [ad(0, F, se(25000), NO), ad(0, F, UN, NO)]),
        ("SE25k no + leave 0", [ad(0, F, se(25000), NO), ad(0, LEAVE)]),
        ("SE25k no + 1000", [ad(0, F, se(25000), NO), ad(1000)]),
        ("SE25k no + 100000.01", [ad(0, F, se(25000), NO), ad(100000.01)]),
        ("SE100000.01 no", [ad(0, F, se(100000.01), NO)]),
        ("30k F + UNABLE ended no", [ad(30000, F), ad(10000, UN, NO)]),
        ("30k F SE25k", [ad(30000, F, se(25000))]),
        ("F ended30k no", [ad(30000, F, NO)]),
        ("F ended30k + SE25k no", [ad(30000, F, se(25000), NO)]),
    ]


def test_named():
    lines = []
    table = {}
    for y in (2022, 2023, 2024, 2026, 2031):
        ks = {2022: "3", 2023: "3", 2024: "32", 2026: "3210", 2031: "31"}[y]
        kids = [kid(y, k) for k in ks] + [kid(y, "3", FC)]
        rs = rows(y)
        res = award(y, [a + kids for _, a in rs])
        lines.append(f"{y}: own {' '.join(ks)} | foster 3")
        for (name, a), r in zip(rs, res):
            r = r[len(a):]
            table.setdefault(name, []).append(" ".join(f"{x:.0f}" for x in r[:-1]) + f" |{r[-1]:.0f}")
    lines += [f"{n:32s}" + " ; ".join(v) for n, v in table.items()]
    pytest.fail("\n".join(lines))


def test_description():
    lines = []
    f3, o3 = kid(2026, "3", FC), kid(2026, "3")
    L = lines.append
    y = 2026
    sim = build(y, [
        [ad(30000, F), f3],
        [ad(30000, F), f3, {**kid(y, "1"), "is_looked_after_by_local_authority": True}],
        [ad(30000, F), f3, kid(y, "1", FC)],
        [ad(60000, F), kid(y, "2", FC), kid(y, "2")],
        [ad(0, F, se(25000), NO), ad(30000), f3, o3, kid(y, "1")],
        [ad(1000, F), f3, o3],
        [ad(0, F, se(25000)), f3],
    ])
    for v in (OUT, "extended_childcare_entitlement_total_per_child", "universal_childcare_entitlement", "targeted_childcare_entitlement"):
        L(v[:45] + " " + " ".join(f"{x:.2f}" for x in sim.calculate(v, y)))
    r = award(2024, [[ad(60000, F), kid(2024, "2", FC)]])
    s = build(2024, [[ad(60000, F), kid(2024, "2", FC)]])
    L("2024 two: " + str(r) + str(s.calculate("targeted_childcare_entitlement", 2024)))
    L("2019 low: " + str(award(2019, [[ad(1000, F), kid(2019, "3", FC), kid(2019, "3")]])))
    vol = {"hours_worked": 100}
    b = kid(2031, "1", FC)
    L("2031 vol two babies/no/ended/no/partner ended/no/only fosters/no: " + str(award(2031, [
        [ad(0, F, vol), b, b], [ad(0, F, vol, NO), b, b],
        [ad(1000, F), b], [ad(1000, F, NO), b],
        [ad(30000, F), ad(30000), b], [ad(30000, F), ad(30000, NO), b],
        [ad(0, F, se(25000)), b], [ad(0, F, se(25000), NO), b, kid(2031, "1"), kid(2031, "3")],
    ])))
    s = build(2031, [[ad(0, F, se(25000), NO), ad(30000), b, kid(2031, "1"), kid(2031, "3")]])
    L("2031 couple hh: " + " ".join(f"{v}={float(s.calculate(v, 2031).sum()):.2f}" for v in ("household_benefits", "gov_spending", "gov_balance", "household_net_income")))
    for y in (2028, 2029, 2030, 2031):
        pays = [100000.01, 100160, 100165, 100170, 100175, 100180, 100185, 100190, 100195]
        r = award(y, [[ad(p, F), kid(y, "3", FC), kid(y, "3")] for p in pays])
        L(f"{y} own three by pay: " + " ".join(f"{p}:{x[2]}" for p, x in zip(pays, r)))
    y = 2026
    r = build(y, [[ad(110000, F), f3]])
    s = build(2020, [[ad(110000, F), kid(2020, "3", FC)]])
    L("2020 110k: " + str(s.calculate(OUT, 2020)))
    pytest.fail("\n".join(lines))


NATIONS = ["LONDON"] * 4 + ["NORTH_EAST", "SOUTH_EAST", "EAST_MIDLANDS", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]


def draw(rng, year):
    """A foster home with the truth beside the entries the input texts ask for."""
    def person(fosters):
        t = {"fosters": fosters}
        t["job"] = rng.choice(["none", "job", "job", "job", "trade", "ended", "voluntary"])
        t["pay"] = rng.choice([1000, 5000, 9000, 15000, 30000, 60000, 100000, 100000.01, 140000])
        t["fpay"] = rng.choice([1000, 8000, 25000, 25000, 40000]) if fosters else 0
        t["exc"] = rng.choice([None] * 5 + ["un", "ca"])
        t["leave"] = t["job"] == "job" and rng.random() < 0.08
        t["start"] = t["job"] == "trade" and rng.random() < 0.3
        return t
    n = rng.choice([1, 2, 2])
    adults = [person(True)] + [person(rng.random() < 0.3) for _ in range(n - 1)]
    own = [rng.choice("321") for _ in range(rng.choice([1, 1, 2]))]
    foster = [rng.choice("31") for _ in range(rng.choice([1, 1, 2]))]
    agreed = [rng.random() < 0.85 for _ in foster]
    return adults, own, foster, agreed, rng.choice(NATIONS)


MINWAGE = {2023: 10.42, 2024: 11.44, 2025: 12.21, 2026: 12.71}


def entries(t, answer):
    d = ad(t["pay"] if t["job"] in ("job", "ended") else 0)
    s = t["fpay"] + (t["pay"] if t["job"] == "trade" else 0)
    d["self_employment_income"] = s
    if t["job"] == "voluntary":
        d["hours_worked"] = 300
    if t["fosters"]:
        d.update(F)
    if t["exc"]:
        d.update(UN if t["exc"] == "un" else CA)
    if t["leave"]:
        d.update(LEAVE)
    if t["start"]:
        d.update(START)
    outside = t["job"] in ("job", "trade")
    needs_no = t["job"] in ("ended", "voluntary") or (t["fosters"] and not outside)
    if answer and needs_no:
        d.update(NO)
    return d


def law(adults, year, strict):
    """Reg 14 to 18 by hand from 30 March 2023: (own child, foster child).
    strict: fostering pay below the minimum does not count, as on main."""
    def meets(t, foster_child):
        outside = t["job"] in ("job", "trade")
        income = (t["pay"] if t["job"] in ("job", "trade", "ended") else 0) + t["fpay"]
        if income > 100000:
            return False
        minimum = MINWAGE.get(year, 13.5) * 16 * 52
        if t["fosters"]:
            if foster_child:
                return outside
            return outside or (t["fpay"] > 0 and (not strict or income >= minimum))
        if t["leave"] or t["start"]:
            return True
        return outside and income >= minimum
    out = []
    for fc in (False, True):
        m = [meets(t, fc) for t in adults]
        ok = all(m[i] or (t["exc"] and any(m[:i] + m[i + 1:])) for i, t in enumerate(adults))
        out.append(ok)
    return out


@pytest.mark.parametrize("answer", [True, False])
def test_drawn(answer):
    lines = []
    count = {}
    examples = {}
    total = 0
    digest = hashlib.sha256()
    for year in range(2023, 2032):
        rng = random.Random(77100 + year)
        homes = [draw(rng, year) for _ in range(120)]
        total += len(homes)
        fams, regs = [], []
        for adults, own, foster, agreed, region in homes:
            kids = [kid(year, k) for k in own]
            kids += [
                kid(year, k, FC if a else {"is_looked_after_by_local_authority": True})
                for k, a in zip(foster, agreed)
            ]
            fams.append([entries(t, answer) for t in adults] + kids)
            regs.append(region)
        got = award(year, fams, regs)
        full = {k: v for k, v in zip("321", award(year, [[ad(30000), kid(year, "3"), kid(year, "2"), kid(year, "1")]])[0][1:])}
        for h, g in zip(homes, got):
            adults, own, foster, agreed, region = h
            england = region not in ("WALES", "SCOTLAND", "NORTHERN_IRELAND")
            o, f = law(adults, year, False)
            os_, _ = law(adults, year, True)
            r = g[len(adults):]
            digest.update(repr((year, r)).encode())
            for i, k in enumerate(own + foster):
                is_own = i < len(own)
                due = england and (o if is_own else (f and agreed[i - len(own)]))
                want = full[k] if due else 0
                diff = round(r[i] - want, 2)
                state = "right" if abs(diff) < 0.02 else ("over" if diff > 0 else "under")
                if state == "under" and is_own and not os_:
                    state = "under, low fostering pay only"
                key = ("own" if is_own else "foster", state)
                c = count.setdefault(key, [0, 0.0])
                c[0] += 1
                c[1] = max(c[1], abs(diff))
                if state != "right":
                    sig = " + ".join(
                        ("F " if t["fosters"] else "") + t["job"]
                        + (f"{t['pay']}" if t["job"] in ("job", "trade", "ended") else "")
                        + (f" fp{t['fpay']}" if t["fosters"] else "")
                        + (f" {t['exc']}" if t["exc"] else "")
                        + (" leave" if t["leave"] else "") + (" start" if t["start"] else "")
                        for t in adults
                    )
                    examples.setdefault(key, []).append(f"{year} {k} {diff}: {sig}")
    lines.append(f"answer={answer} homes={total} digest={digest.hexdigest()[:16]}")
    for k, v in sorted(count.items()):
        lines.append(f"{k}: {v[0]} largest {v[1]}")
    for k, v in sorted(examples.items()):
        lines.append(f"-- {k}")
        lines += ["   " + e for e in v[:14]]
    pytest.fail("\n".join(lines))


KINDS = ["voluntary", "carer ended", "partner ended", "only fosters"]


def test_same_entries():
    """Per kind 1,008 foster homes whose entries leave the answer out, one in ten
    of the homes with those entries being the exception. Agreed foster child."""
    lines = []
    for kind in KINDS:
        right = over = zero = 0
        worst = 0
        for year in range(2023, 2032):
            rng = random.Random(f"p2-{kind}-{year}")
            fams, truth = [], []
            for _ in range(112):
                exception = rng.random() < 0.1
                pay = rng.choice([800, 2000, 12000, 25000, 45000, 80000, 99999, 100000, 120000])
                k = rng.choice("3211")
                a = {
                    "voluntary": ad(0, F, {"hours_worked": rng.choice([50, 400])}),
                    "carer ended": ad(pay, F),
                    "partner ended": ad(rng.choice([1000, 30000]), F),
                    "only fosters": ad(0, F, se(pay)),
                }[kind]
                fam = [a]
                low = False
                if kind == "partner ended":
                    fam.append(ad(pay))
                    low = pay < 12000
                elif rng.random() < 0.5:
                    fam.append(ad(30000))
                fams.append(fam + [kid(year, k, FC)])
                truth.append((exception, pay > 100000 and kind != "voluntary"))
            got = award(year, fams)
            for (exc, _), g in zip(truth, got):
                if g[-1] == 0:
                    zero += 1
                elif exc:
                    over += 1
                    worst = max(worst, g[-1])
                else:
                    right += 1
        lines.append(f"{kind:14s} gains right {right} too much {over} no award either way {zero} largest {worst}")
    pytest.fail("\n".join(lines))


VARS = [
    OUT, "extended_childcare_entitlement_total_per_child", "extended_childcare_entitlement",
    "universal_childcare_entitlement", "targeted_childcare_entitlement", "tax_free_childcare",
    "universal_credit", "child_benefit", "income_tax", "national_insurance",
    "household_benefits", "household_net_income", "gov_balance", "gov_spending", "household_tax",
]


def test_without_fostering():
    """1,020 homes that enter none of the new facts."""
    lines = []
    for year in range(2015, 2032):
        rng = random.Random(5500 + year)
        fams, regs = [], []
        for _ in range(60):
            fam = []
            for _a in range(rng.choice([1, 2])):
                a = ad(rng.choice([0, 0, 1000, 9000, 15000, 30000, 60000, 99999.99, 100000, 100000.01, 130000]))
                a["age"] = rng.choice([19, 24, 35, 50, 68])
                a["self_employment_income"] = rng.choice([0, 0, 0, -500, 1000, 25000])
                a["hours_worked"] = rng.choice([0, 0, 300, 1800])
                a["tax_free_childcare_qualifying_temporary_absence"] = rng.random() < 0.1
                a["tax_free_childcare_self_employment_start_up_period"] = rng.random() < 0.1
                a["uc_limited_capability_for_WRA"] = rng.random() < 0.15
                a["receives_carers_allowance"] = rng.random() < 0.1
                fam.append(a)
            for _c in range(rng.choice([0, 1, 1, 2, 3])):
                c = kid(year, rng.choice("3210"))
                c["is_looked_after_by_local_authority"] = rng.random() < 0.12
                fam.append(c)
            fams.append(fam)
            regs.append(rng.choice(NATIONS))
        sim = build(year, fams, regs)
        parts = []
        for v in VARS:
            a = np.asarray(sim.calculate(v, year))
            parts.append(hashlib.sha256(a.tobytes()).hexdigest()[:6])
        own = np.asarray(sim.calculate(OUT, year))
        parts.append(f"{int((own > 0).sum())}/{float(own.sum()):.2f}")
        lines.append(f"{year} " + " ".join(parts))
    pytest.fail("\n".join(lines))
