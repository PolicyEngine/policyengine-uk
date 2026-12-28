"""Throwaway: results for made-up homes after a fact entered for an earlier year."""

import random

NATIONS = ("LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND")
FACT = {
    "start": "uc_is_in_startup_period",
    "adopt": "uc_is_adopter_in_first_year",
    "foster": "uc_is_responsible_foster_parent_of_child_under_one",
    "tstart": "tax_free_childcare_self_employment_start_up_period",
    "absent": "tax_free_childcare_qualifying_temporary_absence",
    "carer": "tax_free_childcare_on_carers_leave",
}
WAGE = {2017: 7.50, 2018: 7.83, 2019: 8.21, 2020: 8.72, 2021: 8.91, 2022: 9.50}
WAGE |= {2023: 10.42, 2024: 11.44, 2025: 12.21, 2026: 12.71}
YEARS = range(2018, 2027)


def homes():
    r = random.Random(3321077)
    out = []
    for y in YEARS:
        for gap in (1, 2):
            for later in ("none", "false", "true"):
                for j in range(9):
                    kind = r.choice(["start"] * 3 + ["adopt"] * 4 + ["foster"] * 2 + ["tstart"] * 3 + ["absent", "carer"])
                    h = {"y": y, "e": y - gap, "later": later, "kind": kind}
                    h["nation"] = NATIONS[(j + y + gap) % 4]
                    family = kind in ("start", "adopt", "foster")
                    h["couple"] = kind == "carer" or r.random() < 0.5
                    h["holder"] = r.randrange(2) if h["couple"] else 0
                    if family:
                        h["profit"] = r.choice([-1500, 0, 0.01, 1, 600, 2500.55, 6000])
                        h["other"] = r.choice([("pay", 0), ("pay", 0.01), ("pay", 3000), ("pay", 6000), ("profit", 4000), ("profit", -10)])
                        n = 0 if kind == "start" and r.random() < 0.5 else r.choice([0, 1, 1, 2]) if kind == "foster" else r.choice([1, 1, 2])
                        h["capital"] = r.choice([0, 0, 6000, 6250.01, 16000, 16000.01])
                    else:
                        limit = round(16 * 52 * WAGE[y], 2)
                        h["profit"] = r.choice([0, 1, 4000, limit - 0.01, limit, limit + 0.01, 30000])
                        h["other"] = r.choice([("pay", 30000), ("pay", limit), ("pay", limit - 1), ("pay", 100000), ("pay", 100000.01)])
                        n = r.choice([1, 1, 2]); h["capital"] = 0
                        h["cost"] = r.choice([0, 1234.56, 5000, 10000, 10000.05, 12000])
                    h["hours"] = [r.choice([0, 600, 1000, 1820]), r.choice([0, 600, 1000, 1820])]
                    ages = [1, 2, 2, 3, 3, 4, 5, 8, 12, 13] if family else [2, 3, 3, 4, 6]
                    h["ages"] = sorted(r.choice(ages) for _ in range(n))
                    h["lodger"] = r.choice([None, None, "trader", "start"])
                    out.append(h)
    return out


def exact(h):
    """The facts of the outcome year, entered one by one."""
    couple, kids = h["couple"], h["ages"]
    hours = h["hours"]
    if h["kind"] in ("adopt", "foster"):
        nominee = h["holder"]
    else:
        nominee = 0 if not couple or hours[0] <= hours[1] else 1
    return nominee if kids else None


def situation(chosen, corrected):
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, h in chosen:
        y, e = h["y"], h["e"]
        both = lambda v: {e: v, y: v}
        flag = {e: True}
        for x in range(e + 1, y + 1):
            if h["later"] != "none":
                flag[x] = h["later"] == "true"
            elif corrected:
                flag[x] = False
        adults = [{"age": both(35 - 2 * k), "hours_worked": both(h["hours"][k])} for k in range(1 + h["couple"])]
        adults[h["holder"]][FACT[h["kind"]]] = flag
        family = h["kind"] in ("start", "adopt", "foster")
        adults[h["holder"]]["self_employment_income"] = both(h["profit"])
        if h["couple"]:
            what, amount = h["other"]
            name = "employment_income" if what == "pay" else "self_employment_income"
            adults[1 - h["holder"]][name] = both(amount)
        nominee = exact(h)
        people = {f"a{k}": a for k, a in enumerate(adults)}
        for k, age in enumerate(h["ages"]):
            child = {"age": {e: max(0, age - (y - e)), y: age}}
            if not family:
                child["childcare_expenses"] = both(h["cost"])
            if corrected and h["kind"] == "adopt" and age < 4:
                child["child_left_care_status"] = {y: "YES"}
            people[f"c{k}"] = child
        if corrected:
            for k in range(len(adults)):
                adults[k]["uc_is_responsible_carer"] = {y: k == nominee}
        names = [f"{m}{i}" for m in people]
        s["people"] |= dict(zip(names, people.values()))
        unit = {"would_claim_uc": both(family), "would_claim_tfc": both(not family), "would_claim_extended_childcare": both(not family)}
        if h["capital"]:
            unit["benunit_reported_capital"] = both(h["capital"])
        s["benunits"][f"b{i}"] = {"members": names, **unit}
        members = list(names)
        if h["lodger"]:
            lodger = {"age": both(44), "hours_worked": both(1820), "self_employment_income": both(3000)}
            if h["lodger"] == "start":
                lodger[FACT["start"]] = dict(flag)
            if corrected:
                lodger["uc_is_responsible_carer"] = {y: False}
            s["people"][f"l{i}"] = lodger
            s["benunits"][f"m{i}"] = {"members": [f"l{i}"], "would_claim_uc": both(True)}
            members.append(f"l{i}")
        s["households"][f"h{i}"] = {"members": members, "region": both(h["nation"])}
    return s


OUT = ("universal_credit", "cost_of_living_means_tested_payment", "tax_free_childcare", "extended_childcare_entitlement", "targeted_childcare_entitlement")


def run(part):
    import pytest
    from policyengine_uk import Simulation

    groups = {}
    for i, h in enumerate(homes()):
        groups.setdefault((h["y"], h["e"], h["later"]), []).append((i, h))
    cells = {}
    for n, ((y, _, _), chosen) in enumerate(groups.items()):
        if n % 4 != part:
            continue
        got = []
        for corrected in (False, True):
            simulation = Simulation(situation=situation(chosen, corrected))
            got.append([simulation.calculate(v, y, map_to="household") for v in OUT])
        for j, (i, _) in enumerate(chosen):
            text = ["/".join(f"{float(c[j]):.2f}".replace(".00", "").removeprefix("0") for c in g).rstrip("/") for g in got]
            cells[i] = text[0] if text[0] == text[1] else f"{text[0]}={text[1]}"
    lines, line = [], ""
    for i, cell in sorted(cells.items()):
        cell = f"{i}:{cell} "
        if len(line) + len(cell) > 385:
            lines.append("H " + line)
            line = ""
        line += cell
    pytest.fail("\n".join(["homes", *lines, "H " + line]), pytrace=False)


def test_part_0():
    run(0)


def test_part_1():
    run(1)


def test_part_2():
    run(2)


def test_part_3():
    run(3)
