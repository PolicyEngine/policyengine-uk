"""Throwaway: whole households, on main and with the change."""
import hashlib
import random
import numpy as np
from policyengine_uk import Simulation
from policyengine_uk.tests.rs_oracle_tool import *

NEW = PREM in VARS
OUT = ["council_tax_reduction_premiums", "council_tax_reduction_applicable_amount", "council_tax_reduction"]


def show(lines):
    raise AssertionError("\n".join("@@ " + str(x)[:700] for x in lines))


def home(nation, year, families, tenure="OWNED_OUTRIGHT", **k):
    return build([(nation, families, tenure)], year, **k)


def build(homes, year, reform=None):
    people, bus, hhs = {}, {}, {}
    for h, (nation, families, tenure) in enumerate(homes):
        members = []
        for u, family in enumerate(families):
            ids = [f"p{h}_{u}_{i}" for i in range(len(family))]
            members += ids
            for i, f in zip(ids, family):
                f = {"state_pension": 14000 if f["age"] >= 66 else 0, **f}
                people[i] = {k: {year: v} for k, v in f.items() if k in VARS}
            bus[f"b{h}_{u}"] = {"members": ids, "would_claim_uc": {year: False}}
        hhs[f"h{h}"] = {"members": members, "country": {year: nation}, "region": {year: "SOUTH_EAST" if nation == "ENGLAND" else nation},
                        "tenure_type": {year: tenure}, "council_tax": {year: 2000}, "savings": {year: 0}}
        if tenure != "OWNED_OUTRIGHT":
            hhs[f"h{h}"]["rent"] = {year: 6000}
    kw = {"reform": reform} if reform else {}
    return Simulation(situation={"people": people, "benunits": bus, "households": hhs}, **kw)


def figures(sim, year, names=OUT):
    r = []
    for v in names:
        try:
            r.append([round(float(x), 2) for x in np.asarray(sim.calculate(v, year))])
        except Exception as e:
            r.append(f"{type(e).__name__}: {str(e)[:40]}")
    return r


AA = {"aa_category": "HIGHER"}
A = {**AA, "age": 80}
B = {**AA, "age": 78}
BODY = [{**AA, "age": 80}, {"age": 78, AS: True}]


def test_years():
    out = []
    for year in (2013, 2014, 2018, 2021, 2030, 2035):
        for nation in ("ENGLAND", "SCOTLAND", "WALES"):
            row = []
            for name, c in (("stopped", BODY), ("none", [A, B]), ("carer", [{**A, CS: True}, B])):
                row.append(figures(home(nation, year, [c]), year)[::2])
            out.append((year, nation, row))
    show(out)


def test_examples():
    pip = {"pip_dl_category": "STANDARD", "age": 40}
    ca, csp, uc = ({k: True} for k in ("receives_carers_allowance", "receives_carer_support_payment", "has_uc_award_with_carer_element"))
    P = {**A, CS: True}
    rows = [
        ("BODY", "ENGLAND", 2026, [BODY]), ("patient first", "ENGLAND", 2026, [[P, B], [{**pip, **ca}]]),
        ("patient second", "ENGLAND", 2026, [[B, P], [{**pip, **ca}]]),
        ("A two residents E24", "ENGLAND", 2024, [[{**AA, "age": 75, CS: True}, {**AA, "age": 73}], [{"age": 45, "is_blind": True, **csp}, {**AA, "age": 43, **uc}]]),
        ("A E24 PIP", "ENGLAND", 2024, [[{**AA, "age": 75, CS: True}, {**AA, "age": 73}], [{"age": 45, "is_blind": True, **csp}, {**pip, "age": 43, **uc}]]),
        ("A W26 18k", "WALES", 2026, [[{**AA, "age": 75, CS: True, "state_pension": 18000}, {**AA, "age": 73, "state_pension": 18000}], [{"age": 45, "is_blind": True, **csp}, {**pip, "age": 43, **uc}]]),
        ("alone E24", "ENGLAND", 2024, [[{"age": 75, "is_blind": True, AS: True, CS: True, **uc}, {**AA, "age": 73, **csp}]]),
        ("ADP resident W26", "WALES", 2026, [BODY, [{"age": 40, "adp_daily_living": 4000}]]),
        ("resident stopped", "ENGLAND", 2026, [[A, B], [{"age": 40, PS: True}]]),
        ("son 19 in family", "ENGLAND", 2026, [[*BODY, {"age": 19, "is_child_or_qualifying_young_person_for_child_benefit": True}]]),
        ("single patient", "ENGLAND", 2026, [[{"age": 80, AS: True}]]),
        ("NI", "NORTHERN_IRELAND", 2026, [BODY]),
        ("two couples", "ENGLAND", 2026, [BODY, BODY]),
        ("mixed age 60", "ENGLAND", 2026, [[A, {"age": 60, PS: True}]]),
        ("rent", "ENGLAND", 2026, [BODY], "RENT_FROM_COUNCIL"),
    ]
    out, homes = [], {}
    for name, nation, year, fam, *t in rows:
        s = home(nation, year, fam, *t)
        out.append((name, figures(s, year, OUT + ["housing_benefit_severe_disability_premium", "pension_credit"] + [PREM] * NEW)))
        homes.setdefault(year, []).append((nation, fam, *(t or ["OWNED_OUTRIGHT"])))
    for year, hs in homes.items():
        a = figures(build(hs, year), year)
        b = figures(build(hs[::-1], year), year)
        one = [sum((figures(build([h], year), year)[k] for h in hs), []) for k in range(3)]
        two = [sum((figures(build([h], year), year)[k] for h in hs[::-1]), []) for k in range(3)]
        out.append(("together = alone", year, a == one, b == two))
    show(out)


def test_reforms():
    from policyengine_core.reforms import Reform
    base = "gov.dwp.disability_premia."
    el = "gov.local_authorities.council_tax_reduction.pensioners.severe_disability_premium_counts_uc_carer_element."
    pip = {"pip_dl_category": "STANDARD", "age": 40, "has_uc_award_with_carer_element": True}
    homes = [("ENGLAND", [BODY], "OWNED_OUTRIGHT"), ("ENGLAND", [[B, {**A, CS: True}], [pip]], "OWNED_OUTRIGHT"),
             ("WALES", [BODY, [{"age": 25, "adp_daily_living": 4000}]], "OWNED_OUTRIGHT"),
             ("SCOTLAND", [[A, {"age": 78, "adp_daily_living": 4000, CS: True}]], "OWNED_OUTRIGHT"),
             ("WALES", [[{**A, AS: True}, {"age": 78, "adp_daily_living": 4000, AS: True}]], "OWNED_OUTRIGHT"),
             ("ENGLAND", [[A, B]], "OWNED_OUTRIGHT")]
    span = "2026-01-01.2027-12-31"
    out = [("none", figures(build(homes, 2026), 2026))]
    for name, r in [("single 100", {base + "severe_single": {span: 100}}), ("couple 300", {base + "severe_couple": {span: 300}}),
                    ("age 30", {base + "severe_non_dependant_age": {span: 30}}),
                    ("list AA only", {base + "severe_qualifying_benefits": {span: ["attendance_allowance"]}}),
                    ("list without AA", {base + "severe_qualifying_benefits": {span: ["pip_dl", "adp_daily_living"]}}),
                    ("list empty", {base + "severe_qualifying_benefits": {span: []}}),
                    ("element off", {el + "england": {span: False}} if NEW else {})]:
        try:
            out.append((name, figures(build(homes, 2026, Reform.from_dict(r, country_id="uk") if r else None), 2026)))
        except Exception as e:
            out.append((name, type(e).__name__, str(e)[:200]))
    show(out)


def test_carry_over_and_branches():
    out = []
    for given in ((2025,), (2026,), (2025, 2026)):
        fam = {"a": {"age": 80, "aa_category": "HIGHER"}, "b": {"age": 78, "aa_category": "HIGHER"}}
        people = {k: {x: {2025: y, 2026: y} for x, y in f.items()} for k, f in fam.items()}
        for k in people:
            people[k]["state_pension"] = {2025: 14000, 2026: 14000}
            people[k][CF] = {y: k == "b" for y in given}
            people[k][CS] = {2025: k == "a", 2026: k == "a"}
        s = {"people": people, "benunits": {"x": {"members": ["a", "b"]}}, "households": {"h": {"members": ["a", "b"], "country": {2025: "ENGLAND", 2026: "ENGLAND"}, "tenure_type": {2025: "OWNED_OUTRIGHT", 2026: "OWNED_OUTRIGHT"}, "council_tax": {2025: 2000, 2026: 2000}}}}
        sim = Simulation(situation=s)
        out.append((given, [[x.tolist() for x in (np.asarray(sim.calculate(CF, y)),)] + figures(sim, y) for y in (2025, 2026)]))
        sim = Simulation(situation=s)
        br = sim.get_branch("other")
        out.append(("branch", figures(br, 2026), "clone", figures(sim.clone(), 2026)))
        sim = Simulation(situation=s)
        sim.set_input(CF, 2026, np.array([True, True]))
        out.append(("set_input both", figures(sim, 2026)))
    show(out)


def test_digests():
    """No hospital input, and who is cared for with them: the same on main and here."""
    out = []
    for nation in ("ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"):
        for year in (2015, 2017, 2023, 2026):
            rng = random.Random(f"digest {nation} {year}")
            homes = [draw(rng, year, rng.random() < 0) for _ in range(500)]
            sim = simulate(nation, year, homes)
            care = hashlib.sha256(np.asarray(sim.calculate(CF, year)).tobytes()).hexdigest()[:12]
            other = hashlib.sha256()
            for v in ("housing_benefit_severe_disability_premium", "pension_age_severe_disability_premium", "pension_credit", "severe_disability_minimum_guarantee_addition"):
                other.update(np.asarray(sim.calculate(v, year)).tobytes())
            for home in homes:
                for unit in home:
                    for p in unit:
                        p["cs"] = p["as"] = p["ps"] = False
                    if rng.random() < 0.3:
                        unit.append({**unit[0], "age": rng.choice([10, 16, 19]), "care": set()})
                    elif rng.random() < 0.2:
                        for p in unit:
                            p["age"] = max(20, p["age"] - 30)
            sim = simulate(nation, year, homes)
            d = hashlib.sha256()
            for v in OUT + ["household_net_income"]:
                d.update(np.asarray(sim.calculate(v, year)).tobytes())
            out.append((nation[:2], year, care, other.hexdigest()[:12], d.hexdigest()[:12]))
    show(out)


def test_reduction_follows_the_premium():
    out = []
    for nation in ("ENGLAND", "SCOTLAND", "WALES"):
        rng = random.Random("red" + nation)
        homes = [draw(rng, 2026, False) for _ in range(1500)]
        sim = simulate(nation, 2026, homes)
        new, old = (np.asarray(sim.calculate(v, 2026), float) for v in (PREM if NEW else OLD, OLD))
        after = np.asarray(sim.calculate("council_tax_reduction", 2026), float)
        other = simulate(nation, 2026, homes)
        if NEW:
            other.set_input(PREM, 2026, old)
        before = np.asarray(other.calculate("council_tax_reduction", 2026), float)
        k = np.repeat(np.arange(len(homes)), [len(h) for h in homes])
        down = np.bincount(k, new < old - 0.01, len(homes)) > 0
        up = np.bincount(k, new > old + 0.01, len(homes)) > 0
        if len(after) == len(k):
            d = np.bincount(k, after - before, len(homes))
        else:
            d = after - before
        out.append((nation, "down", int(down.sum()), "up", int(up.sum()), "reduction fell", int((d < -0.01).sum()), "fell without", int(((d < -0.01) & ~down).sum()), "rose without", int(((d > 0.01) & ~up).sum())))
    show(out)
