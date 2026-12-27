"""Throwaway reader's table for one review. Made-up homes only."""

import hashlib
from random import Random

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.system import system

COUNT = "housing_benefit_unused_bedrooms"
OTHER = "has_other_housing_benefit_shared_rate_exemption"
NEW = COUNT in system.variables
AREAS = [
    ("SOUTH_EAST", "MAIDSTONE"),
    ("WALES", "CARDIFF"),
    ("SCOTLAND", "LOTHIAN"),
    ("NORTHERN_IRELAND", "BELFAST"),
]
CHILD = {y: 66.90 for y in range(2015, 2020)}
CHILD.update({2020: 68.27, 2021: 68.60, 2022: 70.80, 2023: 77.78, 2024: 83.24})
CHILD.update({2025: 84.66}, **{})
CHILD.update({y: 87.88 for y in range(2026, 2031)})
OUT = [
    "housing_benefit",
    "housing_benefit_entitlement",
    "housing_benefit_LHA_rate",
    "housing_benefit_LHA_allowed_bedrooms",
    "is_housing_benefit_young_individual",
    "universal_credit",
    "uc_housing_costs_element",
    "pension_credit",
    "best_start_grant",
    "best_start_foods",
]
CAT = {"A": 0, "B": 1, "C": 2, "D": 3, "E": 4}


def draw(rng, year):
    area = rng.choice(AREAS)
    kind = rng.choice(
        ["placed", "placed", "adopt", "gap", "gap", "gap", "none", "none", "leaver"]
    )
    age = rng.choice([19, 21, 24, 25, 31, 34, 35, 36, 40, 45, 55, 58, 70, 75])
    couple = rng.random() < 0.3
    own = [
        (rng.choice([1, 5, 8, 9, 10, 12, 15]), rng.random() < 0.5)
        for _ in range(rng.choice([0, 0, 0, 1, 1, 2]) if age > 24 and age < 60 else 0)
    ]
    placed = []
    if kind in ("placed", "adopt"):
        placed = [
            (rng.choice([1, 5, 9, 12, 15]), rng.random() < 0.5)
            for _ in range(rng.choice([1, 1, 2]))
        ]
    if kind == "leaver":
        placed = [(rng.choice([16, 17]), rng.random() < 0.5)]
    care = rng.choice(["", "", "", "claimant", "own", "placed"])
    lodger = rng.random() < 0.15
    uc = age < 66 and rng.random() < 0.2
    entry = rng.choice([None, 0, 0, 0, 1, 2]) if kind != "leaver" else rng.choice([0, 0, None])
    young = age < 35 and not couple and not own
    return dict(
        region=area[0], brma=area[1], kind=kind, age=age, couple=couple, own=own,
        placed=placed, care=care, lodger=lodger, uc=uc, entry=entry,
        other=bool(young and rng.random() < 0.25),
        shares=rng.random() < 0.08,
        apart=bool(len(own) > 1 and rng.random() < 0.3),
        pay=rng.choice([0, 0, 0, 5000, 8000, 12000, 14500, 20000, 26000]),
        loss=rng.choice([0, 0, 0, 0, -1500, 4000]),
        rent=rng.choice([0, 4000, 5323.24, 7000, 8975.20, 10830.04, 14000, 21000, 40000]),
        beds=rng.choice([0, 1, 2, 3, 4]),
    )


def situation(homes, year, entries=True, cats=None, amounts=None, extra=None):
    y = lambda v: {year: v}
    people, units, places = {}, {}, {}
    use = NEW and entries
    for i, h in enumerate(homes):
        members, ids = [], []

        def add(name, **facts):
            base = dict(
                is_household_head=False, is_claimant_or_partner=False, is_male=True,
                employment_income=0, self_employment_income=0,
                is_looked_after_by_local_authority=False, is_placed_for_adoption=False,
                is_housing_benefit_approved_foster_parent_without_placement=False,
                is_approved_foster_parent_without_placement=False,
                dla_sc_middle_plus=False, has_non_resident_overnight_carer=False,
                is_child_who_cannot_share_bedroom=False, housing_benefit_reported=0,
                is_excluded_from_benefits_under_leaving_care_act=False,
                current_education="NOT_IN_EDUCATION",
            )
            base.update(facts)
            people[f"{name}{i}"] = {k: y(v) for k, v in base.items()}
            ids.append(f"{name}{i}")

        gap = h["kind"] == "gap"
        care = h["care"]
        add("claimant", age=h["age"], is_household_head=True, is_claimant_or_partner=True,
            employment_income=h["pay"], self_employment_income=h["loss"],
            is_housing_benefit_approved_foster_parent_without_placement=gap,
            is_approved_foster_parent_without_placement=gap,
            dla_sc_middle_plus=care == "claimant",
            has_non_resident_overnight_carer=care == "claimant",
            housing_benefit_reported=0 if h["uc"] else 1, **h.get("facts", {}))
        if h["couple"]:
            add("partner", age=h["age"], is_claimant_or_partner=True, is_male=False)
        for j, (a, m) in enumerate(h["own"]):
            c = care == "own" and j == 0
            add(f"own{j}_", age=a, is_male=m, dla_sc_middle_plus=c,
                has_non_resident_overnight_carer=c,
                is_child_who_cannot_share_bedroom=h["apart"] and j == 0,
                current_education="PRIMARY")
        for j, (a, m) in enumerate(h["placed"]):
            c = care == "placed" and j == 0
            add(f"placed{j}_", age=a, is_male=m, dla_sc_middle_plus=c,
                has_non_resident_overnight_carer=c,
                is_looked_after_by_local_authority=h["kind"] != "adopt",
                is_placed_for_adoption=h["kind"] == "adopt",
                is_excluded_from_benefits_under_leaving_care_act=h["kind"] == "leaver",
                current_education="UPPER_SECONDARY" if a > 15 else "PRIMARY")
        fam = list(ids)
        unit = dict(claims_universal_credit=h["uc"], would_claim_uc=h["uc"],
                    housing_benefit_shares_accommodation=h["shares"])
        if use:
            unit[OTHER] = h["other"]
        if cats is not None:
            unit["housing_benefit_LHA_category"] = cats[i]
        if amounts is not None:
            unit["housing_benefit_applicable_amount"] = float(amounts[i])
        units[f"family{i}"] = {"members": fam, **{k: y(v) for k, v in unit.items()}}
        if h["lodger"]:
            add("adult", age=45, is_claimant_or_partner=True, employment_income=9000)
            unit = dict(claims_universal_credit=False, would_claim_uc=False,
                        housing_benefit_shares_accommodation=False)
            if use:
                unit[OTHER] = False
            if cats is not None:
                unit["housing_benefit_LHA_category"] = "B"
            if amounts is not None:
                unit["housing_benefit_applicable_amount"] = 0.0
            units[f"family{i}x"] = {"members": [ids[-1]], **{k: y(v) for k, v in unit.items()}}
        place = dict(region=h["region"], brma=h["brma"], tenure_type=h.get("tenure", "RENT_PRIVATELY"),
                     rent=h["rent"], num_bedrooms=h["beds"], council_tax=1000, savings=0)
        place.update(extra or {})
        if use:
            place[COUNT] = -1 if h["entry"] is None else h["entry"]
        places[f"home{i}"] = {"members": ids, **{k: y(v) for k, v in place.items()}}
    return {"people": people, "benunits": units, "households": places}


def first(sim, homes, name, year):
    """The claimant family's value in each home."""
    values = np.asarray(sim.calculate(name, year))
    index, k = [], 0
    for h in homes:
        index.append(k)
        k += 2 if h["lodger"] else 1
    if len(values) == k:
        return values[index]
    return values


def law_category(homes, year, base):
    """Regs 2(1), 13D(2), (3A), (3B), worked apart from the model's own test."""
    g = {n: first(base, homes, n, year) for n in (
        "housing_benefit_LHA_allowed_bedrooms", "housing_benefit_LHA_additional_bedrooms",
        "housing_benefit_has_non_dependant", "housing_benefit_severe_disability_premium_applies")}
    out = []
    for i, h in enumerate(homes):
        ni = h["region"] == "NORTHERN_IRELAND"
        dated = year >= 2017 or not ni
        carer = h["kind"] in ("placed", "adopt", "gap")
        spare = h["entry"] != 0
        leaver = h["kind"] == "leaver"
        if leaver and h["entry"] is None:
            out.append(None)
            continue
        qualifies = carer and spare
        care = h["care"] == "claimant"
        if year >= 2017:
            care |= h["care"] == "own" and bool(h["own"])
            care |= h["care"] == "placed" and bool(h["placed"]) and (qualifies or leaver)
        rooms = (g["housing_benefit_LHA_allowed_bedrooms"][i]
                 - g["housing_benefit_LHA_additional_bedrooms"][i]
                 + care + (qualifies and dated) + leaver)
        young = (not h["couple"] and not h["own"] and h["age"] < 35
                 and h["care"] != "claimant" and not (qualifies and dated) and not h["other"])
        sdp = bool(g["housing_benefit_severe_disability_premium_applies"][i])
        lodged = bool(g["housing_benefit_has_non_dependant"][i]) or leaver
        if not sdp and ((young and not lodged) or (rooms == 1 and h["shares"])):
            out.append("A")
        else:
            out.append("BCDE"[min(int(round(rooms)), 4) - 1])
    return out


def short(h):
    return (f"{h['brma'][:4]} {h['kind']} {h['age']}{'+p' if h['couple'] else ''} own{[a for a, _ in h['own']]} "
            f"pl{[a for a, _ in h['placed']]} care:{h['care']} pay{h['pay']} se{h['loss']} rent{h['rent']} "
            f"{'lodger ' if h['lodger'] else ''}{'other ' if h['other'] else ''}{'shares ' if h['shares'] else ''}e{h['entry']}")


@pytest.mark.parametrize("years", [(2015, 2019, 2023, 2027), (2016, 2020, 2024, 2028),
                                   (2017, 2021, 2025, 2029), (2018, 2022, 2026, 2030)])
def test_draws(years):
    lines = []
    for year in years:
        rng = Random(f"e3-{year}")
        homes = [draw(rng, year) for _ in range(110)]
        base = Simulation(situation=situation(homes, year, entries=False))
        parts = [np.round(np.asarray(base.calculate(n, year), dtype=float), 2) for n in OUT]
        digest = hashlib.sha256(b"".join(p.tobytes() for p in parts)).hexdigest()[:10]
        main = first(base, homes, "housing_benefit", year)
        ucmain = first(base, homes, "universal_credit", year)
        line = f"{year} hash {digest} hb>0 {int((main > 0).sum())} sum {main.sum():.2f}"
        if NEW:
            blank = [{**h, "entry": None, "other": False} for h in homes]
            none = Simulation(situation=situation(blank, year))
            same = all(np.array_equal(np.asarray(none.calculate(n, year)), np.asarray(base.calculate(n, year))) for n in OUT)
            sim = Simulation(situation=situation(homes, year))
            hb = first(sim, homes, "housing_benefit", year)
            uc = first(sim, homes, "universal_credit", year)
            law = law_category(homes, year, base)
            got = [getattr(c, "name", str(c)) for c in first(sim, homes, "housing_benefit_LHA_category", year)]
            cats = [l if l else g for l, g in zip(law, got)]
            wrong = [i for i in range(len(homes)) if cats[i] != got[i]]
            l1 = first(Simulation(situation=situation(homes, year, cats=cats)), homes, "housing_benefit", year)
            amount = first(base, homes, "housing_benefit_applicable_amount", year) + np.array(
                [52 * CHILD[year] * len(h["own"]) for h in homes])
            l2 = first(Simulation(situation=situation(homes, year, cats=cats, amounts=amount)), homes, "housing_benefit", year)
            moved = np.abs(hb - main) > 0.01
            f1 = (np.abs(hb - l1) > np.abs(main - l1) + 0.01) & moved
            f2 = (np.abs(hb - l2) > np.abs(main - l2) + 0.01) & moved
            line += (f" | none=main {same} moved {int(moved.sum())} up {int((hb > main + .01).sum())} ucmoved {int((uc != ucmain).sum())}"
                     f" catwrong {len(wrong)} {sorted({homes[i]['kind'] for i in wrong})} off-law1 {int((np.abs(hb - l1) > .01).sum())}"
                     f" further1 {int(f1.sum())} further2 {int(f2.sum())} (own {sum(bool(homes[i]['own']) for i in np.flatnonzero(f2))},"
                     f" leaver {sum(homes[i]['kind'] == 'leaver' for i in np.flatnonzero(f2))})")
            lines.append(line)
            for i in np.flatnonzero(f1 | f2)[:3]:
                lines.append(f"  {short(homes[i])}: main {main[i]:.2f} here {hb[i]:.2f} law {l2[i]:.2f} (model amounts {l1[i]:.2f}) {got[i]}/{cats[i]}")
            for i in [j for j in wrong if homes[j]["kind"] != "leaver"][:2]:
                lines.append(f"  CAT {short(homes[i])}: {got[i]}/{cats[i]}")
        else:
            lines.append(line)
    pytest.fail("\n".join(l[:390] for l in lines), pytrace=False)


def one(year=2024, **facts):
    home = dict(region="SOUTH_EAST", brma="MAIDSTONE", kind="gap", age=40, couple=False, own=[],
                placed=[], care="", lodger=False, uc=False, entry=None, other=False, shares=False,
                apart=False, pay=0, loss=0, rent=21000, beds=2)
    home.update(facts)
    return home


HOMES = [
    ("1 Maid 40 gap", 2024, one()),
    ("2 Maid 40 foster 5", 2024, one(kind="placed", placed=[(5, True)])),
    ("3 Maid 31 foster 5", 2024, one(kind="placed", placed=[(5, True)], age=31)),
    ("4 Card couple 40 foster", 2023, one(region="WALES", brma="CARDIFF", couple=True, kind="placed", placed=[(5, True)])),
    ("5 Loth 40 adopt", 2025, one(region="SCOTLAND", brma="LOTHIAN", kind="adopt", placed=[(1, True)])),
    ("6 Belf 40 gap", 2024, one(region="NORTHERN_IRELAND", brma="BELFAST")),
    ("7 Belf 40 gap", 2016, one(region="NORTHERN_IRELAND", brma="BELFAST")),
    ("8 Maid 40 foster, care", 2024, one(kind="placed", placed=[(5, True)], care="placed")),
    ("9 Maid 40 foster, care", 2016, one(kind="placed", placed=[(5, True)], care="placed")),
    ("10 Maid 70 gap", 2024, one(age=70)),
    ("11 Maid 40 gap pay 14500", 2024, one(pay=14500)),
    ("12 Maid 40 gap UC", 2024, one(uc=True)),
    ("13 Maid 31 foster UC", 2024, one(uc=True, age=31, kind="placed", placed=[(5, True)])),
    ("14 Maid 40 own 8 gap pay 14500", 2024, one(own=[(8, True)], pay=14500)),
    ("15 Maid 40 own 8 gap pay 20000", 2024, one(own=[(8, True)], pay=20000)),
    ("16 Maid 40 leaver 17", 2024, one(kind="leaver", placed=[(17, True)])),
    ("17 Maid 31 leaver 17", 2024, one(kind="leaver", placed=[(17, True)], age=31)),
    ("18 Maid 24 gap care leaver, sharing", 2024, one(age=24, shares=True, other=True)),
    ("19 Loth 40 own 8 gap pay 20000", 2026, one(region="SCOTLAND", brma="LOTHIAN", own=[(8, True)], pay=20000)),
    ("21 Maid 40 gap ESA support 7186.40", 2024, one(facts={"esa_contrib_reported": 7186.40, "esa_includes_support_component": True})),
    ("22 Maid 40 gap PIP mobility pay 14500", 2024, one(pay=14500, facts={"pip_m_category": "STANDARD", "is_disabled_for_benefits": False})),
    ("23 Maid 40 leaver 17 and 5", 2024, one(kind="leaver", placed=[(17, True), (5, True)], beds=2)),
    ("24 Card 40 own 8 gap pay 14500", 2024, one(region="WALES", brma="CARDIFF", own=[(8, True)], pay=14500)),
    ("20 Maid 40 gap, 2021", 2021, one(rent=12000)),
]


def test_named():
    lines = []
    for name, year, home in HOMES:
        cells = []
        for entry in (None, 0, 1) if NEW else (None,):
            sim = Simulation(situation=situation([{**home, "entry": entry}], year))
            cells.append(" ".join(f"{sim.calculate(n, year)[0]:.2f}" for n in ("housing_benefit", "universal_credit")))
            if entry is None:
                extra = " ".join(f"{sim.calculate(n, year)[0]:.2f}" for n in (
                    "housing_benefit_applicable_income", "housing_benefit_applicable_amount", "uc_housing_costs_element"))
        lines.append(f"{name} {year} (HB UC): {' | '.join(cells)} || income amount uchousing {extra}")
    pytest.fail("\n".join(lines), pytrace=False)


def plain(entry, years=(2020, 2021, 2022), second=False):
    a = lambda v: {y: v for y in years}
    people = {"a": {"age": a(40), "is_household_head": a(True), "housing_benefit_reported": a(1),
                    "is_housing_benefit_approved_foster_parent_without_placement": a(True)}}
    units = {"fa": {"members": ["a"], "claims_universal_credit": a(False)}}
    home = {"region": a("SOUTH_EAST"), "brma": a("MAIDSTONE"), "tenure_type": a("RENT_PRIVATELY"), "rent": a(21000)}
    places = {"ha": {"members": ["a"], **home}}
    if entry is not None:
        places["ha"][COUNT] = entry
    if second:
        people["b"] = dict(people["a"])
        units["fb"] = {"members": ["b"], "claims_universal_credit": a(False)}
        places["hb"] = {"members": ["b"], **home}
    return {"people": people, "benunits": units, "households": places}


def test_forms():
    if not NEW:
        pytest.skip("no such input")
    from policyengine_core.model_api import Reform

    lines = []

    def show(name, make, years=(2020, 2021, 2022)):
        try:
            sim = make()
            lines.append(f"{name}: " + " | ".join(
                f"{y} {np.asarray(sim.calculate(COUNT, y)).tolist()} {np.round(np.asarray(sim.calculate('housing_benefit', y)), 2).tolist()}" for y in years))
        except Exception as error:
            lines.append(f"{name}: {type(error).__name__} {str(error)[:150]!r}")

    S = lambda s, **k: (lambda: Simulation(situation=s, **k))
    show("no entry", S(plain(None)))
    for v in (0, 1, 2, -1, -5, 0.4, 0.9, 1.5, True, False, None, "0"):
        show(f"2020:{v!r}", S(plain({2020: v})))
    show("all three 0", S(plain({2020: 0, 2021: 0, 2022: 0})))
    show("scalar 0", S(plain(0)))
    show("12 months 0", S(plain({f"2020-{m:02d}": 0 for m in range(1, 13)})))
    show("one month 0", S(plain({"2021-06": 0})))
    show("year:2020:2", S(plain({"year:2020:2": 0})))
    show("backwards", S(plain({2020: 0})), (2022, 2021, 2020))
    show("later only", S(plain({2022: 0})))
    show("two homes, first 0", S(plain({2020: 0}, second=True)))

    def later():
        sim = Simulation(situation=plain(None))
        sim.calculate("housing_benefit", 2021)
        sim.set_input(COUNT, 2021, np.array([0]))
        return sim

    show("set_input 2021 after a run", later)

    def cloned():
        sim = Simulation(situation=plain({2020: 0}))
        sim.calculate("housing_benefit", 2020)
        return sim.clone()

    show("clone", cloned)

    def branch():
        sim = Simulation(situation=plain({2020: 0}))
        other = sim.get_branch("x")
        return other

    show("branch", branch)

    class off(Reform):
        def apply(self):
            self.neutralize_variable(COUNT)

    show("reform neutralizes", S(plain({2020: 0}), reform=off))

    class carry(Reform):
        def apply(self):
            self.modify_parameters(lambda p: p) if False else None

    show("reform dict LHA age", S(plain({2020: 0}), reform={
        "gov.dwp.LHA.shared_accommodation_age_threshold": {"2020-01-01.2100-12-31": 45}}))
    show("reform dict carer room off", S(plain({2020: 1}), reform={
        "gov.dwp.LHA.qualifying_parent_or_carer.great_britain": {"2020-01-01.2100-12-31": False}}))
    axes = plain({2020: 0})
    axes["axes"] = [[{"name": "employment_income", "count": 3, "min": 0, "max": 20000, "period": 2020}]]
    show("axes", S(axes), (2020, 2021))
    axes = plain(None)
    axes["axes"] = [[{"name": COUNT, "count": 3, "min": 0, "max": 2, "period": 2020}]]
    show("axes over count", S(axes), (2020, 2021))
    pytest.fail("\n".join(l[:390] for l in lines), pytrace=False)


def council(entry=None, beds=3, own=((8, True), (9, True)), placed=((5, True),), leaver=False, care=False, pay=0):
    y = lambda v: {2024: v}
    people = {"a": dict(age=40, is_household_head=True, is_claimant_or_partner=True, housing_benefit_reported=1, employment_income=pay)}
    for i, (a, m) in enumerate(own):
        people[f"o{i}"] = dict(age=a, is_male=m, is_claimant_or_partner=False)
    for i, (a, m) in enumerate(placed):
        people[f"p{i}"] = dict(age=a, is_male=m, is_claimant_or_partner=False, is_looked_after_by_local_authority=True,
                               is_excluded_from_benefits_under_leaving_care_act=leaver, dla_sc_middle_plus=care,
                               has_non_resident_overnight_carer=care, current_education="UPPER_SECONDARY" if a > 15 else "PRIMARY")
    place = dict(region="SOUTH_EAST", brma="MAIDSTONE", tenure_type="RENT_FROM_COUNCIL", rent=9600, num_bedrooms=beds)
    if entry is not None and NEW:
        place[COUNT] = entry
    ids = list(people)
    return {"people": {k: {n: y(v) for n, v in f.items()} for k, f in people.items()},
            "benunits": {"f": {"members": ids, "claims_universal_credit": y(False), "would_claim_uc": y(False)}},
            "households": {"h": {"members": ids, **{k: y(v) for k, v in place.items()}}}}


def test_combo():
    lines = []
    for name, facts in [
        ("sons apart, foster 5, 3 beds", {}),
        ("same, foster child needs care", dict(care=True)),
        ("no own child, leaver 17, 2 beds", dict(own=(), placed=((17, True),), leaver=True, beds=2)),
        ("sons apart, pay 14500", dict(pay=14500)),
        ("no own child, foster 5, 1 bed", dict(own=(), beds=1)),
    ]:
        out = []
        for e in (None, 0, 1):
            sim = Simulation(situation=council(entry=e, **facts))
            out.append(f"{e}: {sim.calculate('housing_benefit', 2024)[0]:.2f}")
        lines.append(f"council {name}: " + " | ".join(out))
    if NEW:
        for years in ({2024: True}, {2024: True, 2025: False}, {2024: True, 2025: True}, {}):
            a = lambda v: {2024: v, 2025: v}
            sim = Simulation(situation={
                "people": {"a": {"age": {2024: 24, 2025: 25}, "is_household_head": a(True), "housing_benefit_reported": a(1)}},
                "benunits": {"f": {"members": ["a"], "claims_universal_credit": a(False), "would_claim_uc": a(False), "housing_benefit_shares_accommodation": a(False), **({OTHER: years} if years else {})}},
                "households": {"h": {"members": ["a"], "region": a("SOUTH_EAST"), "brma": a("MAIDSTONE"), "tenure_type": a("RENT_PRIVATELY"), "rent": a(21000)}}})
            lines.append(f"care leaver 24 then 25, exemption {years}: " + " ".join(f"{y} {sim.calculate('housing_benefit', y)[0]:.2f}" for y in (2024, 2025)))
        for shares in (True, False):
            sim = Simulation(situation=situation([one(age=24, shares=shares, other=True, entry=0)], 2024))
            lines.append(f"24 carer care leaver shares={shares} e0: {sim.calculate('housing_benefit', 2024)[0]:.2f}")
        for own in ([], [(15, True), (5, True)]):
            h = one(region="NORTHERN_IRELAND", brma="BELFAST", kind="placed", placed=[(15, True), (5, True)], own=own, apart=bool(own), beds=3, rent=40000)
            row = []
            for e in (None, 0):
                sim = Simulation(situation=situation([{**h, "entry": e}], 2021))
                row.append(f"{e}: {sim.calculate('housing_benefit_LHA_category', 2021)[0]} {sim.calculate('housing_benefit', 2021)[0]:.2f}")
            lines.append(f"Belfast 2021 own {own} apart 3 beds: " + " | ".join(row))
    pytest.fail("\n".join(lines), pytrace=False)
