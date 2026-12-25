"""Throwaway reader's test: made-up homes only."""
import hashlib
from collections import defaultdict
from random import Random

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Scenario, Simulation

UC, HB = "uc_housing_costs_element", "housing_benefit_entitlement"
KNOWN = set(CountryTaxBenefitSystem().variables)


def clean(data, year):
    out = {}
    for group, items in data.items():
        out[group] = {}
        for name, facts in items.items():
            out[group][name] = {
                k: (v if k == "members" else {year: v})
                for k, v in facts.items()
                if k == "members" or k in KNOWN
            }
    return out


def home(year, people, fams=None, **house):
    """people: {name: facts with 'fam'}"""
    p, b = {}, {}
    for n, f in people.items():
        f = dict(f)
        fam = f.pop("fam", "f")
        p[n] = f
        b.setdefault(fam, {"members": []})["members"].append(n)
    for fam, facts in (fams or {}).items():
        b[fam].update(facts)
    h = {"members": list(people), "tenure_type": "RENT_FROM_COUNCIL", "rent": 9600, "num_bedrooms": 2, "country": "ENGLAND"}
    h.update(house)
    return {"people": p, "benunits": b, "households": {"h": h}}


HEAD = {"age": 45, "is_household_head": True, "is_claimant_or_partner": True}
Z = {"housing_benefit_applicable_income": 0}


def named_old():
    c = {}
    c["single 1 spare"] = (2026, home(2026, {"a": HEAD}, {"f": Z}))
    c["grown son is joint tenant in same unit, 2 bed"] = (2026, home(2026, {"a": HEAD | {"is_liable_for_household_rent": True}, "b": {"age": 25, "is_male": True, "is_claimant_or_partner": False, "is_liable_for_household_rent": True}}, {"f": Z}))
    c["same, son not a tenant"] = (2026, home(2026, {"a": HEAD, "b": {"age": 25, "is_claimant_or_partner": False}}, {"f": Z | {"housing_benefit_non_dep_deductions": 0, "uc_non_dep_deductions": 0}}))
    for r in (3, 4):
        c[f"joint tenants, foster 17-year-old, {r} bed"] = (2026, home(2026, {"a": HEAD, "k": {"age": 17, "is_claimant_or_partner": False, "is_looked_after_child": True, "current_education": "UPPER_SECONDARY"}, "b": {"age": 40, "fam": "g", "is_claimant_or_partner": True}}, {"f": Z, "g": Z | {"liable_for_share_of_household_rent": True}}, num_bedrooms=r))
        c[f"one tenant, foster 17-year-old, {r} bed"] = (2026, home(2026, {"a": HEAD, "k": {"age": 17, "is_claimant_or_partner": False, "is_looked_after_child": True, "current_education": "UPPER_SECONDARY"}}, {"f": Z}, num_bedrooms=r))
    c["two families, each its own benunit_rent, 2 bed"] = (2026, home(2026, {"a": HEAD, "b": {"age": 40, "fam": "g", "is_claimant_or_partner": True}}, {"f": Z | {"benunit_rent": 4800}, "g": Z | {"benunit_rent": 4800}}))
    c["same, second marked as joint tenant"] = (2026, home(2026, {"a": HEAD, "b": {"age": 40, "fam": "g", "is_claimant_or_partner": True}}, {"f": Z | {"benunit_rent": 4800}, "g": Z | {"benunit_rent": 4800, "liable_for_share_of_household_rent": True}}))
    c["lodger, 2 bed"] = (2026, home(2026, {"a": HEAD, "b": {"age": 40, "fam": "g", "is_claimant_or_partner": True, "rent_paid_as_lodger": 3000}}, {"f": Z, "g": Z}))
    c["non-dependant son own family, 2 bed"] = (2026, home(2026, {"a": HEAD, "b": {"age": 30, "fam": "g", "is_claimant_or_partner": True}}, {"f": Z, "g": Z}))
    c["pensioner parent of the tenant, 2 bed"] = (2026, home(2026, {"a": HEAD, "b": {"age": 80, "fam": "g", "is_claimant_or_partner": True}}, {"f": Z, "g": Z}))
    c["soldier son away, 2 bed"] = (2026, home(2026, {"a": HEAD, "b": {"age": 22, "fam": "g", "is_claimant_or_partner": True, "is_away_on_armed_forces_operations": True}}, {"f": Z, "g": Z}))
    c["foster child 8, 2 bed"] = (2026, home(2026, {"a": HEAD, "k": {"age": 8, "is_looked_after_child": True}}, {"f": Z}))
    c["two boys, one can't share, 3 bed"] = (2026, home(2026, {"a": HEAD, "k": {"age": 8, "is_male": True, "is_child_who_cannot_share_bedroom": True}, "l": {"age": 7, "is_male": True}}, {"f": Z}, num_bedrooms=3))
    c["couple who can't share, 2 bed"] = (2026, home(2026, {"a": HEAD | {"is_member_of_couple_who_cannot_share_bedroom": True}, "b": {"age": 44, "is_claimant_or_partner": True}}, {"f": Z}))
    c["mixed-age couple 60/70, 3 bed"] = (2026, home(2026, {"a": HEAD | {"age": 60}, "b": {"age": 70, "is_claimant_or_partner": True}}, {"f": Z}, num_bedrooms=3))
    c["council pitch, mobile home"] = (2026, home(2026, {"a": HEAD}, {"f": Z}, accommodation_type="MOBILE"))
    c["private tenant, 4 bed"] = (2026, home(2026, {"a": HEAD}, {"f": Z}, num_bedrooms=4, tenure_type="RENT_PRIVATELY"))
    c["owner, 4 bed"] = (2026, home(2026, {"a": HEAD}, {"f": Z}, num_bedrooms=4, rent=0, tenure_type="OWNED_OUTRIGHT"))
    c["bedrooms -1"] = (2026, home(2026, {"a": HEAD}, {"f": Z}, num_bedrooms=-1))
    c["bedrooms not entered"] = (2026, home(2026, {"a": HEAD}, {"f": Z}, num_bedrooms=0))
    c["rent 0"] = (2026, home(2026, {"a": HEAD}, {"f": Z}, rent=0))
    c["rent -100"] = (2026, home(2026, {"a": HEAD}, {"f": Z}, rent=-100))
    c["working couple, child care, Tax-Free Childcare or UC"] = (2026, home(2026, {"a": HEAD | {"employment_income": 45000}, "b": {"age": 40, "is_claimant_or_partner": True, "employment_income": 38000}, "k": {"age": 2, "childcare_expenses": 16000}}, num_bedrooms=4))
    c["shared owner"] = (2026, home(2026, {"a": HEAD}, {"f": Z | {"is_shared_ownership_tenancy": True}}))
    for y in (2021, 2022):
        c[f"sanctuary home {y}"] = (y, home(y, {"a": HEAD}, {"f": Z | {"meets_sanctuary_scheme_exemption": True}}))
    c["capped couple, 4 children, London"] = (2026, home(2026, {"a": HEAD, "b": {"age": 40, "is_claimant_or_partner": True}} | {f"k{i}": {"age": 3 + 3 * i, "is_male": True} for i in range(4)}, region="LONDON", rent=16000, num_bedrooms=4))
    for y in range(2015, 2028):
        c[f"Northern Ireland {y}"] = (y, home(y, {"a": HEAD}, {"f": Z}, country="NORTHERN_IRELAND", region="NORTHERN_IRELAND"))
    c["Scotland"] = (2026, home(2026, {"a": HEAD}, {"f": Z}, country="SCOTLAND", region="SCOTLAND"))
    G = Z | {"liable_for_share_of_household_rent": True}
    for r in (2, 3, 4):
        c[f"son joint tenant same unit, {r} bed"] = (2026, home(2026, {"a": HEAD | {"is_liable_for_household_rent": True}, "b": {"age": 25, "is_male": True, "is_claimant_or_partner": False, "is_liable_for_household_rent": True}}, {"f": Z}, num_bedrooms=r))
        c[f"son joint tenant own unit, {r} bed"] = (2026, home(2026, {"a": HEAD, "b": {"age": 25, "is_male": True, "is_claimant_or_partner": True, "fam": "g"}}, {"f": Z, "g": G}, num_bedrooms=r))
    for r in (3, 4):
        c[f"joint tenants, foster 15-year-old, {r} bed"] = (2026, home(2026, {"a": HEAD, "k": {"age": 15, "is_claimant_or_partner": False, "is_looked_after_child": True}, "b": {"age": 40, "is_claimant_or_partner": True, "fam": "g"}}, {"f": Z, "g": G}, num_bedrooms=r))
    for y in (2016, 2026):
        c[f"joint tenants both need night care {y}, 4 bed"] = (y, home(y, {"a": HEAD | {"meets_lha_overnight_care_condition": True}, "b": {"age": 40, "is_claimant_or_partner": True, "fam": "g", "meets_lha_overnight_care_condition": True}}, {"f": Z, "g": G}, num_bedrooms=4))
    c["joint tenants each one boy of 8 and 9, 4 bed"] = (2026, home(2026, {"a": HEAD, "k": {"age": 8, "is_male": True}, "b": {"age": 40, "is_claimant_or_partner": True, "fam": "g"}, "l": {"age": 9, "is_male": True, "fam": "g"}}, {"f": Z, "g": G}, num_bedrooms=4))
    c["Wales"] = (2026, home(2026, {"a": HEAD}, {"f": Z}, country="WALES", region="WALES"))
    return c


def rooms_for(kids):
    if not kids:
        return 0
    (a, m), *rest = kids
    best = [rooms_for(rest)]
    for i, (x, n) in enumerate(rest):
        if m == n or max(a, x) < 10:
            best.append(rooms_for(rest[:i] + rest[i + 1:]))
    return 1 + min(best)


def named():
    c = {}
    B = {"age": 40, "is_claimant_or_partner": True, "fam": "g"}
    c["two families, each personal_rent 4800, 2 bed"] = (2026, home(2026, {"a": HEAD | {"personal_rent": 4800}, "b": B | {"personal_rent": 4800}}, {"f": Z, "g": Z}))
    c["head family only has personal_rent 9600, 2 bed, other family none"] = (2026, home(2026, {"a": HEAD | {"personal_rent": 9600}, "b": B}, {"f": Z, "g": Z}))
    c["two families, each benunit_rent 4800, 2 bed"] = (2026, home(2026, {"a": HEAD, "b": B}, {"f": Z | {"benunit_rent": 4800}, "g": Z | {"benunit_rent": 4800}}))
    c["same, private"] = (2026, home(2026, {"a": HEAD, "b": B}, {"f": Z | {"benunit_rent": 4800}, "g": Z | {"benunit_rent": 4800}}, tenure_type="RENT_PRIVATELY"))
    c["grandparent carer, night care child, 3 bed"] = (2026, home(2026, {"a": HEAD, "k": {"age": 8, "meets_lha_overnight_care_condition": True}}, {"f": Z}, num_bedrooms=3))
    c["UC NI 2020 HB reported"] = (2020, home(2020, {"a": HEAD | {"housing_benefit_reported": 9600}}, {"f": {"would_claim_uc": False}}, country="NORTHERN_IRELAND", region="NORTHERN_IRELAND"))
    return c


NATIONS = ["ENGLAND", "ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]


def draw(rng, year, i, money):
    """A home and what I read from the law: (UC S, HB rent) by family."""
    kind = rng.choice(["single", "couple", "nondep", "joint", "lodger", "pension", "mixed", "private", "specified"])
    nation = rng.choice(NATIONS)
    beds = rng.choice([0, 1, 1, 2, 2, 3, 3, 4, 5, 6, 7])
    rent = rng.choice([0, 1, 5200, 7000.37, 9600, 12345.67, 20000])
    people = {"a": {"age": 40, "is_household_head": True, "is_claimant_or_partner": True}}
    fams = {"f": {}}
    couple = kind in ("couple", "mixed") or rng.random() < 0.3
    if kind == "pension":
        people["a"]["age"], couple = 75, False
    if couple:
        people["b"] = {"age": 75 if kind == "mixed" else 38, "is_claimant_or_partner": True}
    kids = [] if kind in ("pension", "mixed") else [(rng.choice([0, 5, 9, 10, 12, 15]), rng.random() < 0.5) for _ in range(rng.randrange(5))]
    fosters = 0
    for j, (age, male) in enumerate(kids):
        people[f"k{j}"] = {"age": age, "is_male": male}
    if kids and kind != "joint" and rng.random() < 0.15:
        people["fc"] = {"age": 7, "is_looked_after_child": True}
        fosters = 1
    care = rng.random() < 0.15
    if care:
        people["a"]["meets_lha_overnight_care_condition"] = True
    extra = 0
    if kind in ("nondep", "joint", "lodger"):
        people["x"] = {"age": 45, "fam": "g", "is_claimant_or_partner": True}
        fams["g"] = {}
        if kind == "joint":
            fams["g"]["liable_for_share_of_household_rent"] = True
        if kind == "lodger":
            people["x"]["rent_paid_as_lodger"] = 2600
    if kind == "specified":
        fams["f"]["in_specified_or_temporary_accommodation"] = True
    if money:
        people["a"]["employment_income"] = rng.choice([0, 0, 6000, 15000, 30000])
        if couple:
            people["b"]["employment_income"] = rng.choice([0, 0, 12000])
        people["a"]["self_employment_income"] = rng.choice([0, 0, -500])
        if rng.random() < 0.5 and year < 2027:
            people["a"]["housing_benefit_reported"] = 1000
            fams["f"]["would_claim_uc"] = False
    else:
        for f in fams.values():
            f["housing_benefit_applicable_income"] = 0
    tenure = "RENT_PRIVATELY" if kind == "private" else rng.choice(["RENT_FROM_COUNCIL", "RENT_FROM_HA"])
    data = home(year, people, fams, num_bedrooms=beds, rent=rent, tenure_type=tenure, country=nation, region={"ENGLAND": "SOUTH_EAST"}.get(nation, nation))
    # the law
    base = 1 + rooms_for(kids) + fosters + care
    uc_rooms = base + (kind == "nondep")
    hb_rooms = base + (kind in ("nondep", "lodger", "joint"))

    def cut(allowed):
        s = beds - allowed
        return 0 if beds <= 0 or s <= 0 else 0.14 if s == 1 else 0.25

    ni = nation == "NORTHERN_IRELAND"
    uc = 1 - cut(uc_rooms)
    hb = 1 - cut(hb_rooms)
    if kind == "private":
        uc = hb = None
    if kind == "joint":
        uc = 1
    if kind in ("pension", "mixed", "specified"):
        hb = 1
    if ni and not (2018 <= year <= 2024):  # the pull request's own dates
        uc = uc and 1
    if ni and year not in (2020, 2021):
        hb = hb and 1
    share = 0.5 if kind == "joint" else 1
    return data, dict(kind=kind, nation=nation, year=year, beds=beds, rent=rent, uc=uc, hb=hb, share=share)


def merge(cases, year):
    data = {"people": {}, "benunits": {}, "households": {}}
    for i, case in enumerate(cases):
        for g, items in clean(case, year).items():
            for n, f in items.items():
                f = dict(f)
                if "members" in f:
                    f["members"] = [f"{i}_{m}" for m in f["members"]]
                data[g][f"{i}_{n}"] = f
    return data


def by_home(sim, name, year, data):
    """first family's value"""
    v = sim.calculate(name, year)
    names = [n.split("_")[0] for n in data["benunits"]]
    out = {}
    for n, x in zip(names, np.asarray(v)):
        out.setdefault(n, float(x))
    return [out[k] for k in out]


OFF = {"gov.dwp.social_rent.one_spare": 0, "gov.dwp.social_rent.two_or_more_spare": 0}
VARS = ["universal_credit", "housing_benefit", "household_net_income", "uc_housing_costs_element", "housing_benefit_entitlement", "council_tax_benefit", "child_tax_credit", "working_tax_credit", "pension_credit", "benefit_cap_reduction", "income_support", "uc_work_allowance", "council_tax_reduction"]


def runs(year):
    rng = Random(year * 13 + 5)
    drawn = [draw(rng, year, i, True) for i in range(140)]
    data = merge([d for d, _ in drawn], year)
    return drawn, data


def test_2024():
    drawn, data = runs(2024)
    a, b = Simulation(situation=data), Simulation(situation=data, scenario=Scenario(parameter_changes=OFF))
    d = np.asarray(a.calculate("household_net_income", 2024), float) - np.asarray(b.calculate("household_net_income", 2024), float)
    i = [j for j in np.flatnonzero(-d > np.array([w["rent"] for _, w in drawn]) * 0.25 + 0.05)][0]
    rows = []
    for v in ["household_benefits", "scottish_child_payment", "best_start_foods", "free_school_meals", "warm_home_discount", "tv_licence", "cost_of_living_support_payment", "free_school_fruit_veg", "winter_fuel_allowance", "child_benefit", "healthy_start_vouchers", "best_start_grants", "social_tariff", "council_tax_less_benefit", "household_tax"]:
        if v in KNOWN:
            try:
                x, y = (np.asarray(s.calculate(v, 2024, map_to="household"), float)[i] for s in (a, b))
                rows.append(f"  {v}: {x:.2f} was {y:.2f}")
            except Exception as e:
                rows.append(f"  {v}: {e!r}"[:100])
    h = a.tax_benefit_system.variables["household_benefits"]
    for v in list(getattr(h, "adds", None) or []) if not isinstance(getattr(h, "adds", None), str) else []:
        x, y = (np.asarray(s.calculate(v, 2024, map_to="household"), float)[i] for s in (a, b))
        if abs(x - y) > 0.01:
            rows.append(f"  * {v}: {x:.2f} was {y:.2f}")
    pytest.fail("\n" + "\n".join(rows))


@pytest.mark.parametrize("part", [0, 1, 2, 3])
def test_drawn_money(part):
    on_branch = "is_shared_ownership_tenancy" in KNOWN
    rows = []
    for year in list(range(2015, 2028))[part::4]:
        rng = Random(year * 13 + 5)
        drawn = [draw(rng, year, i, True) for i in range(140)]
        data = merge([d for d, _ in drawn], year)
        names = ["universal_credit", "housing_benefit", "household_net_income"]

        def run(**k):
            sim = Simulation(situation=data, **k)
            return [np.round(np.asarray(sim.calculate(v, year), float), 2) for v in names]

        now = run()
        digest = lambda r: hashlib.sha256(b"".join(x.tobytes() for x in r)).hexdigest()[:10]
        if not on_branch:
            rows.append(f"{year} main digest {digest(now)}")
            continue
        off = run(scenario=Scenario(parameter_changes={"gov.dwp.social_rent.one_spare": 0, "gov.dwp.social_rent.two_or_more_spare": 0}))
        d = now[2] - off[2]
        up = [f"{drawn[i][1]} {d[i]:.2f}" for i in np.flatnonzero(d > 0.02)][:4]
        big = [f"{drawn[i][1]} {d[i]:.2f}" for i in np.flatnonzero(-d > np.maximum(np.array([w['rent'] for _, w in drawn]) * 0.25 + 0.05, 0))][:4]
        odd = [f"{drawn[i][1]} {d[i]:.2f}" for i in np.flatnonzero(np.abs(d) > 0.02) if drawn[i][1]["uc"] in (None, 1) and drawn[i][1]["hb"] in (None, 1)][:4]
        by = defaultdict(list)
        for i, (_, w) in enumerate(drawn):
            if abs(d[i]) > 0.02:
                by[w["nation"][:2] + " " + w["kind"]].append(d[i])
        rows.append(f"{year} zero-rate digest {digest(off)} losers {(d < -0.02).sum()} gainers {(d > 0.02).sum()} mean loss {d[d < -0.02].mean() if (d < -0.02).any() else 0:.0f} max {d.min():.0f}; " + ", ".join(f"{k} {len(v)}x{np.mean(v):.0f}" for k, v in sorted(by.items())) + f" UP{len(up)} BIG{len(big)} ODD{len(odd)}")
    pytest.fail("\n" + "\n".join(rows))
