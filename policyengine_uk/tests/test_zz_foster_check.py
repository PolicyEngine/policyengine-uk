"""Throwaway: drawn families against the regulations, with and without the input."""

import hashlib

import numpy as np
import pytest

from policyengine_uk import Simulation

INPUT = "foster_parent_work_agreed_for_free_hours"
DIS = "extended_childcare_entitlement_limited_capability_or_specified_benefit"
TOTAL = "extended_childcare_entitlement_total_per_child"
TOP = "extended_childcare_entitlement_per_child"
N = 900
REGIONS = ["LONDON", "NORTH_EAST", "SOUTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
# key: (years back, month-day, age, share of the reference a foster child has in 2018)
KIDS = {
    "a": (3, 115, 3, 2 / 3),
    "b": (3, 610, 3, 1),
    "c": (4, 320, 4, 0),
    "d": (1, 1115, 0, 0),
    "e": (2, 501, 2, 0),
    "f": (1, 210, 1, 0),
    "g": (5, 201, 5, 0),
}


def draw(rng, m):
    pays = [0, 0, 1, 1_000, 8_000, m, m - 0.02, m + 0.02, 30_000, 99_999, 100_000, 100_000.02, 100_001, 150_000]
    adults = []
    for i in range(rng.integers(1, 3)):
        a = {"age": int(rng.choice([19, 24, 35, 41])), "is_parent": True,
             "employment_income": float(rng.choice(pays))}
        if rng.random() < 0.15:
            a["self_employment_income"] = float(rng.choice([-500, 500, 20_000]))
        if rng.random() < 0.08:
            a["hours_worked"] = 520.0
        if rng.random() < 0.3:
            a["tax_free_childcare_qualifying_temporary_absence"] = True
        if rng.random() < 0.08:
            a["tax_free_childcare_on_carers_leave"] = True
        if rng.random() < 0.08:
            a["tax_free_childcare_self_employment_start_up_period"] = True
        r = rng.random()
        if r < 0.15:
            a["uc_limited_capability_for_WRA"] = True
        elif r < 0.27:
            a["receives_carers_allowance"] = True
        elif r < 0.35:
            a["esa_contrib"] = 3_000.0
        elif r < 0.42:
            a["uc_limited_capability_for_work"] = True
        a["_given"] = bool(rng.random() < 0.6)
        adults.append(a)
    kids = []
    for _ in range(rng.integers(1, 4)):
        kids.append({"kind": str(rng.choice(list(KIDS), p=[0.35, 0.1, 0.1, 0.15, 0.1, 0.1, 0.1])),
                     "foster": bool(rng.random() < 0.5), "cause": bool(rng.random() < 0.3)})
    r = rng.random()
    older = {"age": 17} if r < 0.1 else {"age": 18} if r < 0.2 and (len(adults) == 2 or adults[0]["age"] >= 35) else None
    region = str(rng.choice(REGIONS, p=[0.4, 0.2, 0.2, 0.08, 0.07, 0.05]))
    return adults, kids, older, region


def simulate(year, families, given, explicit, known):
    people, benunits, homes, rows = {}, {}, {}, []
    def add(name, inputs):
        rows.append(name)
        people[name] = {k: {year: v} for k, v in inputs.items()}
    share_home = None
    for f, (adults, kids, older, region) in enumerate(families):
        members = []
        for i, a in enumerate(adults):
            inputs = {k: v for k, v in a.items() if k != "_given"}
            if known and given and a["_given"]:
                inputs[INPUT] = True
            add(f"f{f}a{i}", inputs); members.append(f"f{f}a{i}")
        for i, k in enumerate(kids):
            back, md, age, _ = KIDS[k["kind"]]
            inputs = {"age": age, "date_of_birth": (year - back) * 10_000 + md}
            if k["foster"]:
                inputs["is_looked_after_by_local_authority"] = True
            if explicit:
                inputs["is_child_parental_leave_is_for"] = k["cause"]
            add(f"f{f}k{i}", inputs); members.append(f"f{f}k{i}")
        if older:
            add(f"f{f}o", {**older, "is_looked_after_by_local_authority": True}); members.append(f"f{f}o")
        benunits[f"b{f}"] = {"members": members}
        # every fifth family lodges with the one before it
        if f % 5 == 4:
            homes[f"h{f-1}"]["members"] += members
        else:
            homes[f"h{f}"] = {"members": list(members), "region": {year: region}}
    # reference: the same kinds of child with one ordinary parent on 30,000
    for r in REGIONS:
        for k, (back, md, age, _) in KIDS.items():
            n = f"r{r}{k}"
            add(n + "p", {"age": 35, "is_parent": True, "employment_income": 30_000.0})
            add(n, {"age": age, "date_of_birth": (year - back) * 10_000 + md, **({"is_child_parental_leave_is_for": False} if explicit else {})})
            benunits["b" + n] = {"members": [n + "p", n]}
            homes["h" + n] = {"members": [n + "p", n], "region": {year: r}}
    sim = Simulation(situation={"people": people, "benunits": benunits, "households": homes})
    index = {n: i for i, n in enumerate(rows)}
    return sim, index


def expected(year, family, explicit, kid, facts):
    """SI 2016/1257 for years to 2022-23, SI 2022/1134 as amended after."""
    adults, kids, older, _ = family
    new = year >= 2023
    placed = any(k["foster"] for k in kids) or bool(older and older["age"] < 18)
    foster = kid["foster"]
    cause = kid["cause"] if explicit else (kid["kind"] == "d" and not foster)
    fosters = [a["_given"] and placed for a in adults]
    if foster and (year < 2018 or not any(fosters)):
        return False

    def direct(i):
        a, f = adults[i], facts[i]
        leave = a.get("tax_free_childcare_qualifying_temporary_absence", False)
        carer = a.get("tax_free_childcare_on_carers_leave", False) and year >= 2024
        start = a.get("tax_free_childcare_self_employment_start_up_period", False)
        pay, trade = a["employment_income"], a.get("self_employment_income", 0)
        working = pay + trade > 0 or a.get("hours_worked", 0) > 0
        if fosters[i]:
            working = working or trade != 0
        working = working or leave or carer or start
        waived = carer or start or (leave and not cause) or (fosters[i] and (foster or new))
        return working and (f["minimum"] or waived) and f["ani"] <= 100_000

    def listed(i):
        return "receives_carers_allowance" in adults[i] or "esa_contrib" in adults[i]

    def meets(i):
        if direct(i):
            return True
        if len(adults) == 1 or not facts[i]["dis"]:
            return False
        if not new and (facts[i]["ani"] > 100_000 or listed(1 - i)):
            return False
        return direct(1 - i)

    return all(meets(i) for i in range(len(adults)))


@pytest.mark.parametrize("explicit", [True, False])
@pytest.mark.parametrize("year", range(2015, 2027))
def test_drawn(year, explicit):
    probe = Simulation(situation={"people": {"x": {"age": {year: 35}}}})
    known = INPUT in probe.tax_benefit_system.variables
    m = round(float(probe.calculate("minimum_wage", year)[0]) * 832, 2)
    rng = np.random.default_rng(year * 10 + explicit + 7_000_000)
    families = [draw(rng, m) for _ in range(N)]
    plain, index = simulate(year, families, False, explicit, known)
    digest = hashlib.sha256()
    for v in (TOTAL, TOP, "universal_childcare_entitlement", "targeted_childcare_entitlement", "tax_free_childcare",
              "universal_credit", "household_net_income", "gov_spending", "is_child_receiving_extended_childcare"):
        digest.update(np.round(np.asarray(plain.calculate(v, year), dtype=np.float64), 2).tobytes())
    old = np.asarray(plain.calculate(TOTAL, year), dtype=float)
    out = f"DIGEST {year} {int(explicit)} {digest.hexdigest()[:16]} paid {(old > 0).sum()}"
    if not known:
        with open("/tmp/zz.txt", "a") as h:
            h.write(out + "\n")
        pytest.fail(out)
    sim, _ = simulate(year, families, True, explicit, known)
    new = np.asarray(sim.calculate(TOTAL, year), dtype=float)
    keep = lambda s: sum(np.asarray(s.calculate(v, year), dtype=float) for v in (TOP, "universal_childcare_entitlement", "targeted_childcare_entitlement"))
    ani = sim.calculate("adjusted_net_income", year)
    minimum = sim.calculate("extended_childcare_entitlement_meets_minimum_income", year)
    dis = sim.calculate(DIS, year)
    wrong, mainwrong, worse, gained, kids_n, paid = [], 0, [], [0, 0], 0, 0
    for f, fam in enumerate(families):
        adults, kids, older, region = fam
        if f % 5 == 4:
            region = families[f - 1][3]
        facts = [{"ani": ani[index[f"f{f}a{i}"]], "minimum": bool(minimum[index[f"f{f}a{i}"]]), "dis": bool(dis[index[f"f{f}a{i}"]])} for i in range(len(adults))]
        for i, k in enumerate(kids):
            j = index[f"f{f}k{i}"]
            ref = old[index[f"r{region}{k['kind']}"]]
            yes = expected(year, fam, explicit, k, facts)
            want = ref * yes * (KIDS[k["kind"]][3] if k["foster"] and year == 2018 else 1)
            kids_n += 1
            paid += want > 0
            bad, was_bad = abs(new[j] - want) > 0.02, abs(old[j] - want) > 0.02
            gained[k["foster"]] += new[j] > old[j] + 0.01
            mainwrong += was_bad
            if bad:
                wrong.append((f, fam, i, round(float(old[j]), 2), round(float(new[j]), 2), round(float(want), 2)))
            if bad and not was_bad:
                worse.append(wrong[-1])
    lost = int((new < old - 0.01).sum()) + int((keep(sim) < keep(plain) - 0.02).sum())
    others = [v for v in ("tax_free_childcare", "universal_childcare_entitlement_eligible", "targeted_childcare_entitlement_eligible") if not np.allclose(np.asarray(sim.calculate(v, year), float), np.asarray(plain.calculate(v, year), float), atol=0.01)]
    def reg93(w):
        kid = w[1][1][w[2]]
        return year < 2023 and not kid["foster"] and kid["cause"] and w[3] == w[4] and any(
            "receives_carers_allowance" in a or "esa_contrib" in a for a in w[1][0])
    nine3 = sum(map(reg93, wrong))
    wrong = [w for w in wrong if not reg93(w)]
    samemain = sum(w[3] == w[4] for w in wrong)
    pytest.fail(f"{out} | kids {kids_n} want {paid} wrong {len(wrong)} reg93 {nine3} same-as-plain {samemain} worse {len(worse)} plainwrong {mainwrong} lost {lost} gained own {int(gained[0])} foster {int(gained[1])} moved {others} || {worse[:1] or [w for w in wrong if w[3] != w[4]][:1] or wrong[:1]}")
