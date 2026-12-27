"""Made-up foster carer homes compared with an award worked out from the regulations."""

import hashlib
import json
from random import Random

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.system import system

COUNT = "housing_benefit_unused_bedrooms"
OTHER = "has_other_housing_benefit_shared_rate_exemption"
HERE = COUNT in system.variables
AREAS = [
    ("SOUTH_EAST", "MAIDSTONE"),
    ("WALES", "CARDIFF"),
    ("SCOTLAND", "LOTHIAN"),
    ("NORTHERN_IRELAND", "BELFAST"),
    ("NORTH_EAST", "SUNDERLAND"),
    ("LONDON", "CENTRAL_LONDON"),
    ("WEST_MIDLANDS", "BIRMINGHAM"),
    ("YORKSHIRE", "LEEDS"),
]
# Dependent children, a week: DWP benefit and pension rates.
CHILD = {2015: 66.90, 2016: 66.90, 2017: 66.90, 2018: 66.90, 2019: 66.90, 2020: 68.27}
PERSON = dict(
    age=40, is_male=True, is_household_head=False, is_claimant_or_partner=False,
    housing_benefit_reported=0, employment_income=0, weekly_hours=0,
    private_pension_income=0, sda_reported=0, esa_contrib_reported=0,
    esa_income_reported=0, esa_includes_support_component=False,
    is_disabled_for_benefits=False, is_blind=False, care_hours=0,
    carers_allowance_reported=0, statutory_maternity_pay=0,
    current_education="NOT_IN_EDUCATION",
    is_looked_after_by_local_authority=False, is_placed_for_adoption=False,
    is_excluded_from_benefits_under_leaving_care_act=False,
    is_housing_benefit_approved_foster_parent_without_placement=False,
    dla_sc_middle_plus=False, cannot_reasonably_share_bedroom_due_to_disability=False,
)
OUT = [
    "housing_benefit", "housing_benefit_LHA_rate", "housing_benefit_LHA_category",
    "housing_benefit_benefit_cap_reduction", "universal_credit", "pension_credit",
    "council_tax_benefit", "best_start_grant", "best_start_foods",
    "northern_ireland_benefit_cap_payment", "warm_home_discount", "income_tax",
    "national_insurance", "housing_benefit_non_dep_deductions",
    "housing_benefit_applicable_income", "housing_benefit_applicable_amount",
    "is_housing_benefit_qualifying_parent_or_carer",
    "is_housing_benefit_young_individual", "household_net_income",
]


def home(rng):
    kind = rng.choice(["placed"] * 4 + ["adopt", "gap", "gap", "gap", "leaver", "leaver"])
    couple = rng.random() < 0.25
    age = rng.choice([19, 22, 24, 25, 29, 31, 33, 34]) if rng.random() < 0.45 else rng.choice([35, 38, 41, 45, 52, 60, 68, 74, 81])
    need = rng.choice([""] * 8 + ["carer", "sda", "sda_work", "support", "wrag", "blind", "uc"])
    if age > 64:
        need = ""
    own = [(rng.randint(0, 17), rng.random() < 0.5) for _ in range(rng.choice([0, 0, 0, 1, 2, 3]))] if age > 34 and age < 60 else []
    if kind == "leaver":
        placed = [rng.choice([16, 17]) for _ in range(rng.choice([1, 1, 2]))]
    elif kind == "gap":
        placed = []
    else:
        placed = [rng.randint(0, 15) for _ in range(rng.choice([1, 1, 2, 3]))]
    guest = rng.choice([""] * 7 + ["idle", "worker", "student", "esa22", "leave", "two"])
    exempt = age < 35 and not couple and not own and rng.random() < 0.3
    special = rng.random() < 0.12 or need == "uc"
    return dict(
        area=rng.randrange(len(AREAS)), kind=kind, couple=couple, age=age, need=need, own=own,
        placed=placed, guest=guest, exempt=exempt, special=special,
        shares=(not exempt) and rng.random() < 0.12,
        rent=rng.choice([5200, 7300, 9100, 12000, 16500, 21000, 32000]),
        pay=rng.choice([0, 0, 0, 0, 3900, 7800, 14500, 19000]) if need in ("", "blind") and age < 66 else 5200 if need == "sda_work" else 0,
        pension=rng.choice([0, 0, 1500, 4000, 6000]) if need == "" else 0,
        count=rng.choice([0] * 7 + [1, 1, -1]),
        savings=rng.choice([0, 0, 0, 7500, 12000]),
        disabled_child=rng.random() < 0.15,
        # Facts with an input of their own that the family leaves out.
        omit=rng.random() < 0.35,
        beds=0,
    )


def child_rooms(kids):
    """Reg 13D(3)(c)-(e)."""
    n = {(o, m): sum((a >= 10) == o and s == m for a, s in kids) for o in (True, False) for m in (True, False)}
    rooms, young = 0, 0
    for m in (True, False):
        rooms += (n[True, m] + 1) // 2
        young += n[False, m] - (1 if n[True, m] % 2 and n[False, m] else 0)
    return rooms + (young + 1) // 2


def occupied(h, year):
    rooms = 1 + {"": 0, "two": 2}.get(h["guest"], 1)
    kids = [c for c in h["own"] if c[0] < 16]
    if h["disabled_child"] and len(kids) > 1 and (year >= 2017 or AREAS[h["area"]][0] != "NORTHERN_IRELAND"):
        rooms += 1 + child_rooms(kids[1:])
    else:
        rooms += child_rooms(kids)
    rooms += sum(a > 15 for a, _ in h["own"])
    if h["kind"] == "leaver":
        rooms += len(h["placed"])
    return rooms


def limit(h, year, rates):
    """The eligible rent: regs 12, 13C and 13D, and reg 3B/3A accommodation."""
    if h["special"]:
        # Exempt accommodation and hostels have no maximum rent (LHA):
        # reg 13C(5)(b) and (d)(ii).
        return h["rent"]
    ni = AREAS[h["area"]][0] == "NORTHERN_IRELAND"
    qualifies = h["kind"] != "leaver" and h["count"] != 0 and (year >= 2017 or not ni)
    if h["kind"] == "leaver":
        qualifies = False
    rooms = occupied(h, year) + qualifies
    young = h["age"] < 35 and not h["couple"] and not h["own"] and not qualifies and not h["exempt"]
    non_dependant = h["guest"] != "" or h["kind"] == "leaver"
    if (young and not non_dependant) or (rooms == 1 and h["shares"]):
        cat = 0
    else:
        cat = min(rooms, 4)
    return min(h["rent"], 52 * rates[h["area"]][cat])


def build(homes, year, entries):
    y = lambda v: {year: v}
    people, units, houses = {}, {}, {}
    for i, h in enumerate(homes):
        members, extra = [], []

        def add(name, to, **k):
            key = f"{name}{i}"
            people[key] = {a: y(b) for a, b in {**PERSON, **k}.items()}
            to.append(key)

        omit = h["omit"]
        need = h["need"]
        add("a", members, age=h["age"], is_household_head=True, is_claimant_or_partner=True,
            housing_benefit_reported=1, employment_income=h["pay"],
            weekly_hours=10 if need == "sda_work" else 20 if h["pay"] else 0,
            private_pension_income=h["pension"], is_blind=need == "blind",
            sda_reported=4000 if need.startswith("sda") else 0,
            esa_contrib_reported=7000 if need == "support" else 5600 if need == "wrag" else 0,
            esa_includes_support_component=need == "support",
            is_disabled_for_benefits=need in ("sda", "sda_work") and not omit,
            care_hours=40 if need == "carer" else 0,
            is_housing_benefit_approved_foster_parent_without_placement=h["kind"] == "gap")
        if h["couple"]:
            add("b", members, age=max(h["age"] - 1, 18), is_male=False, is_claimant_or_partner=True)
        disabled = h["disabled_child"] and sum(a < 16 for a, _ in h["own"]) > 1
        for j, (a, m) in enumerate(sorted(h["own"], key=lambda c: c[0] >= 16)):
            add(f"o{j}_", members, age=a, is_male=m, current_education="UPPER_SECONDARY" if a > 15 else "PRIMARY",
                dla_sc_middle_plus=False, cannot_reasonably_share_bedroom_due_to_disability=False)
        for j, a in enumerate(h["placed"]):
            add(f"p{j}_", members, age=a, current_education="UPPER_SECONDARY" if a > 15 else "PRIMARY",
                is_looked_after_by_local_authority=h["kind"] != "adopt", is_placed_for_adoption=h["kind"] == "adopt",
                is_excluded_from_benefits_under_leaving_care_act=h["kind"] == "leaver" and not omit)
        if disabled:
            first = f"o0_{i}"
            people[first]["dla_sc_middle_plus"] = y(True)
            people[first]["cannot_reasonably_share_bedroom_due_to_disability"] = y(True)
        g = h["guest"]
        for j in range({"": 0, "two": 2}.get(g, 1)):
            key = []
            add(f"g{j}_", key, age={"student": 21, "esa22": 22, "leave": 28}.get(g, 44), is_claimant_or_partner=True,
                employment_income=16000 if g == "worker" else 0, weekly_hours=35 if g in ("worker", "leave") else 0,
                statutory_maternity_pay=9000 if g == "leave" else 0, esa_income_reported=3000 if g == "esa22" else 0,
                current_education="TERTIARY" if g == "student" else "NOT_IN_EDUCATION")
            units[f"ug{j}_{i}"] = dict(
                members=key, claims_universal_credit=y(False), in_specified_or_temporary_accommodation=y(False),
                housing_benefit_permitted_work_disregard=y(0), **({OTHER: y(False)} if HERE else {}))
            extra += key
        units[f"u{i}"] = dict(
            members=members, claims_universal_credit=y(need == "uc"),
            in_specified_or_temporary_accommodation=y(h["special"]),
            housing_benefit_permitted_work_disregard=y(5200 if need == "sda_work" and not omit else 0),
            **({OTHER: y(bool(entries and h["exempt"] and not omit))} if HERE else {}))
        houses[f"h{i}"] = dict(
            members=members + extra, region=y(AREAS[h["area"]][0]), brma=y(AREAS[h["area"]][1]),
            tenure_type=y("RENT_PRIVATELY"), rent=y(h["rent"]), council_tax=y(1300), savings=y(h["savings"]),
            is_shared_accommodation=y(h["shares"]),
            num_bedrooms=y(occupied(h, year) + max(h["count"], 0)),
            **({COUNT: y(h["count"] if entries else -1)} if HERE else {}))
    return dict(people=people, benunits=units, households=houses)


def run(homes, year, entries):
    situation = build(homes, year, entries)
    sim = Simulation(situation=situation)
    unit = [list(situation["benunits"]).index(f"u{i}") for i in range(len(homes))]
    house = np.arange(len(homes))
    out = {}
    for name in OUT:
        if name not in sim.tax_benefit_system.variables:
            continue
        entity = sim.tax_benefit_system.variables[name].entity.key
        value = np.asarray(sim.calculate(name, year, map_to="household") if entity == "person" else sim.calculate(name, year))
        if value.dtype.kind not in "fiub":
            value = np.array([str(v) for v in value])
        out[name] = value[unit] if entity == "benunit" else value[house]
    return out


def rates_of(year):
    y = lambda v: {year: v}
    out = []
    for region, brma in AREAS:
        people, units, houses = {}, {}, {}
        for c in range(5):
            m = [f"a{c}"]
            people[m[0]] = dict(age=y(23 if c == 0 else 40), is_household_head=y(True), is_claimant_or_partner=y(True))
            for k in range(c - 1 if c else 0):
                people[f"k{c}{k}"] = dict(age=y(16), is_claimant_or_partner=y(False), current_education=y("UPPER_SECONDARY"))
                m.append(f"k{c}{k}")
            units[f"u{c}"] = dict(members=m)
            houses[f"h{c}"] = dict(members=m, region=y(region), brma=y(brma), tenure_type=y("RENT_PRIVATELY"), rent=y(40000))
        sim = Simulation(situation=dict(people=people, benunits=units, households=houses))
        out.append([round(float(v) / 52, 2) for v in sim.calculate("housing_benefit_LHA_rate", year)])
    return out


def law(homes, year, base, rates):
    p = system.parameters(f"{year}-04-30").gov.dwp.housing_benefit
    amounts = p.non_dep_deduction.amount
    low, worker = (float(amounts.calc(np.array([v]))[0]) for v in (0.0, 16000 / 52))
    out = []
    for i, h in enumerate(homes):
        ded = {"": 0, "idle": low, "two": 2 * low, "worker": worker, "leave": low, "student": 0, "esa22": 0}[h["guest"]] * 52
        if h["need"] == "blind":
            ded = 0  # reg 74(6)(a)
        income = float(base["housing_benefit_applicable_income"][i])
        amount = float(base["housing_benefit_applicable_amount"][i])
        # What the model leaves out: children's amounts, components, the
        # disability premium, a carer's 20 pounds and permitted work.
        amount += 52 * 66.90 * len(h["own"])
        if h["need"] in ("support", "wrag"):
            amount += 52 * (36.20 if h["need"] == "support" else 29.05)
        if h["need"] == "blind" or (h["need"].startswith("sda") and h["omit"]):
            amount += 52 * 32.25
        if h["need"] == "sda_work" and h["omit"]:
            income = max(0, income - 5200 + 52 * 5)
        award = limit(h, year, rates) - ded - 0.65 * max(0, income - amount)
        award = award if award >= 26 else 0
        if base["housing_benefit"][i] <= 0:
            award = 0
        if base["housing_benefit_benefit_cap_reduction"][i] > 0.01 and h["need"] != "support":
            award = min(award, float(base["housing_benefit"][i]))
        out.append(award)
    return np.array(out)


def spare_rules():
    import policyengine_uk.variables.gov.dwp.housing_benefit_unused_bedrooms as m

    first = m.has_spare_bedroom

    def wider(benunit, period):
        person = benunit.members
        placed16 = benunit.any(person("is_child_or_young_person_placed_with_family", period) & (person("age", period) >= 16))
        return first(benunit, period) | benunit("in_specified_or_temporary_accommodation", period) | placed16

    return wider


def tag(h):
    if h["special"]:
        return "special"
    if h["omit"] and h["kind"] == "leaver":
        return "leaver_omitted"
    if h["omit"] and h["exempt"]:
        return "exempt_omitted"
    if h["omit"]:
        return "other_omitted"
    return "all_entered"


def short(h):
    return "{kind} age{age} {c} {need} own{own} pl{placed} g:{guest} ex{exempt:d} sp{special:d} sh{shares:d} r{rent} pay{pay} pen{pension} n{count} om{omit:d} a{area}".format(c="cpl" if h["couple"] else "", **h)


@pytest.mark.parametrize("year", range(2015, 2031))
def test_homes(year, monkeypatch):
    rng = Random(f"check-{year}-27dec")
    homes = [home(rng) for _ in range(125)]
    base = run(homes, year, False)
    digest = {k: hashlib.sha256(np.asarray(v).tobytes() if v.dtype.kind in "fiub" else "|".join(v).encode()).hexdigest()[:6] for k, v in base.items()}
    whole = hashlib.sha256(json.dumps(digest, sort_keys=True).encode()).hexdigest()[:10]
    lines = [f"{year} blank={whole} HB>0 {int((base['housing_benefit'] > 0).sum())}"]
    if HERE:
        rates = rates_of(year)
        right = law(homes, year, base, rates)
        m, tags = base["housing_benefit"], np.array([tag(h) for h in homes])

        def summary(now, label, examples):
            n = now["housing_benefit"]
            moved = abs(n - m) > 0.01
            far = abs(n - right) > abs(m - right) + 0.02
            text = " ".join(f"{t}:{int((tags == t).sum())}/{int((moved & (tags == t)).sum())}/{int((moved & (abs(n - right) < 0.02) & (tags == t)).sum())}/{int((far & (tags == t)).sum())}" for t in sorted(set(tags)))
            lines.append(f"{year} {label} n/moved/atlaw/further {text}")
            shown = [i for i in np.flatnonzero(far) if tags[i] in examples][:2]
            for i in shown:
                lines.append(f"{year} FAR {tags[i]} m{m[i]:.2f} n{n[i]:.2f} L{right[i]:.2f} {short(homes[i])}"[:330])

        now = run(homes, year, True)
        summary(now, "rule", ("all_entered", "other_omitted"))
        others = {k: int((abs(now[k] - base[k]) > 0.01).sum()) if base[k].dtype.kind in "fiu" else int((now[k] != base[k]).sum()) for k in OUT if k in base}
        lines.append(f"{year} changed " + " ".join(f"{k[-26:]}={v}" for k, v in others.items() if v))
        import policyengine_uk.variables.gov.dwp.housing_benefit_LHA_additional_bedrooms as a
        import policyengine_uk.variables.gov.dwp.is_housing_benefit_qualifying_parent_or_carer as b
        import policyengine_uk.variables.gov.dwp.is_housing_benefit_young_individual as c

        wider = spare_rules()
        for module in (a, b, c):
            monkeypatch.setitem(module.__dict__, "has_spare_bedroom", wider)
        summary(run(homes, year, True), "wider", ("special", "leaver_omitted"))
    pytest.fail("\n".join(lines), pytrace=False)


CARER = dict(age=40, is_household_head=True, is_claimant_or_partner=True, housing_benefit_reported=1)
GAP = dict(CARER, is_housing_benefit_approved_foster_parent_without_placement=True)
NOT_SHARED = dict(claims_universal_credit=False, housing_benefit_shares_accommodation=False)
LEFT = dict(claims_universal_credit=False)
SPECIAL = dict(claims_universal_credit=False, in_specified_or_temporary_accommodation=True)


def foster(age, **k):
    return dict(age=age, is_looked_after_by_local_authority=True, current_education="UPPER_SECONDARY" if age > 15 else "PRIMARY", **k)


M = ("SOUTH_EAST", "MAIDSTONE")
# name: year, area, home facts, families as (facts, [people])
NAMED = {
    "special_40": (2024, M, dict(rent=21000), [(SPECIAL, [GAP])]),
    "special_30": (2024, M, dict(rent=21000), [(SPECIAL, [dict(GAP, age=30)])]),
    "special_2027": (2027, M, dict(rent=21000), [(SPECIAL, [GAP])]),
    "special_uc_2027": (2027, M, dict(rent=21000), [(dict(SPECIAL, claims_universal_credit=True), [GAP])]),
    "foster17_not_said": (2024, M, dict(rent=21000, num_bedrooms=2), [(LEFT, [CARER, foster(17)])]),
    "foster17_said": (2024, M, dict(rent=21000, num_bedrooms=2), [(LEFT, [CARER, foster(17, is_excluded_from_benefits_under_leaving_care_act=True)])]),
    "largest_fall": (2025, M, dict(rent=32000), [(LEFT, [dict(CARER, age=23, private_pension_income=1500), foster(16), foster(17)])]),
    "largest_fall_lca": (2025, M, dict(rent=32000), [(LEFT, [dict(CARER, age=23, private_pension_income=1500), foster(16, is_excluded_from_benefits_under_leaving_care_act=True), foster(17, is_excluded_from_benefits_under_leaving_care_act=True)])]),
    "largest_rise": (2025, ("NORTH_EAST", "SUNDERLAND"), dict(rent=21000), [(NOT_SHARED, [dict(CARER, age=23, employment_income=5000)])]),
    "joint_40": (2024, M, dict(rent=21000, num_bedrooms=2), [(LEFT, [GAP]), (LEFT, [dict(CARER, age=41, is_household_head=False, is_liable_for_household_rent=True)])]),
    "two_foster": (2024, M, dict(rent=21000, num_bedrooms=3), [(LEFT, [dict(GAP, age=60)]), (LEFT, [dict(age=32, is_claimant_or_partner=True), foster(5)])]),
    "leaver24_2024": (2024, M, dict(rent=21000), [(NOT_SHARED, [dict(CARER, age=24)])]),
    "leaver24_2025_wh": (2025, M, dict(rent=21000), [(NOT_SHARED, [dict(CARER, age=24, employment_income=16000)])]),
    "dv30": (2024, M, dict(rent=21000), [(NOT_SHARED, [dict(GAP, age=30)])]),
    "gap31": (2024, M, dict(rent=21000), [(NOT_SHARED, [dict(GAP, age=31)])]),
    "night": (2024, M, dict(rent=21000, num_bedrooms=1), [(LEFT, [CARER, foster(5, dla_sc_middle_plus=True, has_non_resident_overnight_carer=True)])]),
    "sons": (2024, M, dict(rent=21000, num_bedrooms=3), [(LEFT, [GAP, dict(age=17, is_male=True, current_education="UPPER_SECONDARY"), dict(age=16, is_male=True, current_education="UPPER_SECONDARY")])]),
    "sons_lothian_2023": (2023, ("SCOTLAND", "LOTHIAN"), dict(rent=21000, num_bedrooms=3), [(LEFT, [GAP, dict(age=17, is_male=True, current_education="UPPER_SECONDARY"), dict(age=16, is_male=True, current_education="UPPER_SECONDARY")])]),
    "blind_2027": (2027, M, dict(rent=21000), [(dict(SPECIAL, housing_benefit_shares_accommodation=False), [dict(GAP, is_blind=True, employment_income=7100)])]),
    "pen_4706": (2024, M, dict(rent=21000), [(NOT_SHARED, [dict(GAP, private_pension_income=4706)])]),
    "pen_4706.004": (2024, M, dict(rent=21000), [(NOT_SHARED, [dict(GAP, private_pension_income=4706.004)])]),
    "pen_4706.006": (2024, M, dict(rent=21000), [(NOT_SHARED, [dict(GAP, private_pension_income=4706.006)])]),
    "pen_4706.01": (2024, M, dict(rent=21000), [(NOT_SHARED, [dict(GAP, private_pension_income=4706.01)])]),
    "cap": (2024, M, dict(rent=32000, num_bedrooms=3), [(LEFT, [GAP, dict(age=8), dict(age=12, is_male=True), dict(age=11, is_male=False)])]),
    "scotland_pregnant_no_pay": (2024, ("SCOTLAND", "LOTHIAN"), dict(rent=21000), [(NOT_SHARED, [dict(GAP, age=30, best_start_pregnancy_weeks=26, best_start_foods_pregnancy_paid_weeks=20)])]),
}


def test_named():
    lines = []
    for name, (year, (region, brma), house, families) in NAMED.items():
        y = lambda v: {year: v}
        row = []
        for count, other in ((-1, 0), (0, 0), (0, 1), (-1, 1)) if HERE else ((None, 0),):
            people, units, members = {}, {}, []
            keys = sorted({k for _, group in families for person in group for k in person})
            blank = dict(is_male=True, is_household_head=False, is_claimant_or_partner=False, is_liable_for_household_rent=False, current_education="NOT_IN_EDUCATION")
            for u, (facts, group) in enumerate(families):
                own = []
                for person in group:
                    key = f"p{len(people)}"
                    full = {**{k: blank.get(k, 0) for k in keys}, **person}
                    if "is_liable_for_household_rent" in full and full["is_household_head"]:
                        full["is_liable_for_household_rent"] = True
                    people[key] = {k: y(v) for k, v in full.items()}
                    own.append(key)
                units[f"u{u}"] = dict(members=own, **{k: y(v) for k, v in facts.items()}, **({OTHER: y(bool(other))} if HERE else {}))
                members += own
            home_ = dict(members=members, region=y(region), brma=y(brma), tenure_type=y("RENT_PRIVATELY"), num_bedrooms=y(1), would_receive_warm_home_discount=y(True))
            home_.update({k: y(v) for k, v in house.items()})
            if HERE:
                home_[COUNT] = y(count)
            sim = Simulation(situation=dict(people=people, benunits=units, households=dict(h=home_)))
            hb = "/".join(f"{v:.2f}" for v in sim.calculate("housing_benefit", year))
            more = [round(float(np.sum(sim.calculate(v, year))), 2) for v in ("warm_home_discount", "best_start_grant", "best_start_foods", "housing_benefit_benefit_cap_reduction")]
            row.append(hb + ("" if not any(more) else str(more).replace(" ", "")))
        lines.append(f"{name}: " + " | ".join(row))
    pytest.fail("\n".join(lines), pytrace=False)
