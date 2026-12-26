"""Throwaway comparison table; fails on purpose."""
import base64
import json
import zlib
from random import Random

import numpy as np
import pytest

OUT = [
    "housing_benefit_entitlement",
    "uc_housing_costs_element",
    "housing_benefit",
    "universal_credit",
    "household_net_income",
]
REG = ["LONDON", "NORTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
P0 = dict(
    is_claimant_or_partner=False, employment_income=0, self_employment_income=0,
    state_pension_reported=0, meets_lha_overnight_care_condition=False,
    is_child_who_cannot_share_bedroom=False,
    is_member_of_couple_who_cannot_share_bedroom=False,
    is_looked_after_by_local_authority=False, is_placed_for_adoption=False,
    is_away_on_armed_forces_operations=False, is_household_head=False,
    current_education="NOT_IN_EDUCATION", housing_benefit_reported=0,
)
B0 = dict(
    liable_for_share_of_household_rent=False, housing_benefit_protected_social_rent=0,
    is_shared_ownership_tenancy=False, meets_sanctuary_scheme_exemption=False,
    in_specified_or_temporary_accommodation=False, would_claim_uc=True,
)


def adults(r, tag, old):
    lo, hi = (70, 85) if old else (20, 60)
    n = 2 if r.random() < 0.45 else 1
    out = []
    for i in range(n):
        a = r.randint(lo, hi)
        p = dict(id=f"{tag}a{i}", age=a, is_male=r.random() < 0.5, is_claimant_or_partner=True)
        x = r.random()
        if a < 65 and x < 0.4:
            p["employment_income"] = r.choice([3000, 6000, 12000, 20000, 35000])
        elif a < 65 and x < 0.5:
            p["self_employment_income"] = r.choice([-4000, 5000])
        if a >= 70:
            p["state_pension_reported"] = 8000
        if r.random() < 0.12:
            p["meets_lha_overnight_care_condition"] = True
        if r.random() < 0.08:
            p["current_education"] = "TERTIARY"
        out.append(p)
    if n == 2 and r.random() < 0.15:
        out[1]["age"] = 72 if not old else 55
        out[1]["employment_income"] = out[1]["self_employment_income"] = 0
    if n == 2 and r.random() < 0.12:
        out[0]["is_member_of_couple_who_cannot_share_bedroom"] = True
    return out


def kids(r, tag, n):
    out = []
    for i in range(n):
        p = dict(id=f"{tag}k{i}", age=r.randint(0, 15), is_male=r.random() < 0.5)
        x = r.random()
        if x < 0.10:
            p["is_looked_after_by_local_authority"] = True
        elif x < 0.17:
            p["is_placed_for_adoption"] = True
        elif x < 0.27:
            p["is_child_who_cannot_share_bedroom"] = True
        if r.random() < 0.08:
            p["meets_lha_overnight_care_condition"] = True
        out.append(p)
    return out


def draw(seed, n):
    r = Random(seed)
    homes = []
    for h in range(n):
        old = r.random() < 0.12
        kind = r.choice(["one", "one", "one", "nondep", "nondep", "joint"])
        fam = [dict(people=adults(r, "h", old) + kids(r, "h", r.choice([0, 0, 1, 2, 3, 4])))]
        fam[0]["people"][0]["is_household_head"] = True
        if kind == "nondep":
            for j in range(r.choice([1, 1, 2])):
                q = [dict(id=f"n{j}a0", age=r.randint(18, 60), is_male=r.random() < 0.5, is_claimant_or_partner=True)]
                if r.random() < 0.3:
                    q[0]["is_away_on_armed_forces_operations"] = True
                if r.random() < 0.15:
                    q[0]["meets_lha_overnight_care_condition"] = True
                q += kids(r, f"n{j}", r.choice([0, 0, 0, 1]))
                fam.append(dict(people=q))
        if kind == "joint":
            fam.append(dict(people=adults(r, "j", False) + kids(r, "j", r.choice([0, 0, 1, 2])), liable_for_share_of_household_rent=True))
        for f in fam:
            x = r.random()
            if x < 0.06:
                f["is_shared_ownership_tenancy"] = True
            elif x < 0.12:
                f["meets_sanctuary_scheme_exemption"] = True
            elif x < 0.17:
                f["in_specified_or_temporary_accommodation"] = True
            elif x < 0.25:
                f["housing_benefit_protected_social_rent"] = r.choice([3000, 6000, 9000, 12000])
            f["would_claim_uc"] = r.random() < 0.5
        homes.append(dict(
            fam=fam, kind=kind, region=r.choice(REG),
            tenure_type=r.choice(["RENT_FROM_COUNCIL"] * 3 + ["RENT_FROM_HA"] * 3 + ["RENT_PRIVATELY", "OWNED_OUTRIGHT"]),
            rent=r.choice([0, 1, 26, 1000.37, 4000, 6500, 8000, 9600, 14000, 30000]),
            num_bedrooms=r.choice([0, 0, 1, 2, 3, 3, 4, 5, 6, 7]),
            accommodation_type="MOBILE" if r.random() < 0.05 else "FLAT",
        ))
    return homes


def situation(homes, y):
    s = dict(people={}, benunits={}, households={})
    for i, h in enumerate(homes):
        ids = []
        for j, f in enumerate(h["fam"]):
            m = []
            for p in f["people"]:
                k = f"{i}{p['id']}"
                m.append(k)
                q = {**P0, **p}
                q.pop("id")
                s["people"][k] = {a: {y: b} for a, b in q.items()}
            b = {**B0, **{a: v for a, v in f.items() if a != "people"}}
            if not b["would_claim_uc"]:
                s["people"][m[0]]["housing_benefit_reported"] = {y: 1000}
            s["benunits"][f"{i}b{j}"] = dict(members=m, **{a: {y: v} for a, v in b.items() if a in KNOWN})
            ids += m
        s["households"][f"{i}h"] = dict(members=ids, **{a: {y: h[a]} for a in ("region", "tenure_type", "rent", "num_bedrooms", "accommodation_type")})
    return s


KNOWN = set()


def known():
    from policyengine_uk import CountryTaxBenefitSystem

    v = CountryTaxBenefitSystem().variables
    KNOWN.update(k for k in B0 if k in v)
    missing = [k for k in P0 if k not in v]
    assert not missing, missing


def run(homes, y, reform=None):
    from policyengine_uk import Scenario, Simulation

    kw = dict(scenario=Scenario(parameter_changes=reform)) if reform else {}
    sim = Simulation(situation=situation(homes, y), **kw)
    return [[round(float(x), 2) for x in np.asarray(sim.calculate(v, y))] for v in OUT]


def dump(tag, obj):
    t = base64.b64encode(zlib.compress(json.dumps(obj).encode(), 9)).decode()
    pytest.fail(f"@@DUMP {tag} {t} @@END", pytrace=False)


@pytest.mark.parametrize("part", [0, 1, 2, 3])
def test_drawn(part):
    known()
    ys = list(range(2015, 2031))[part::4]
    dump(f"drawn{part}", {y: run(draw(7000 + y, 160), y) for y in ys})


@pytest.mark.parametrize("which", ["zero", "taper"])
def test_reform(which):
    known()
    from policyengine_uk import CountryTaxBenefitSystem

    new = hasattr(CountryTaxBenefitSystem().parameters.gov.dwp, "social_rent")
    out = {}
    for y in (2016, 2023, 2026):
        ref = {"gov.dwp.housing_benefit.means_test.withdrawal_rate": {str(y): 0.5}} if which == "taper" else None
        if which == "zero" and new:
            ref = {f"gov.dwp.social_rent.{k}": {str(y): 0} for k in ("one_spare", "two_or_more_spare")}
        homes = draw(9000 + y, 120)
        for h in homes:
            for f in h["fam"]:
                if which == "zero":
                    f["housing_benefit_protected_social_rent"] = 0
        out[y] = run(homes, y, ref)
    dump(which, out)


def P(i, age, **k):
    return dict(id=i, age=age, is_male=True, **k)


C = dict(is_claimant_or_partner=True)
H = dict(is_household_head=True, **C)


def cases():
    care = dict(meets_lha_overnight_care_condition=True)
    base = dict(kind="x", region="NORTH_EAST", tenure_type="RENT_FROM_COUNCIL", rent=9600, accommodation_type="FLAT")
    out = {}

    def add(name, y, rooms, *fams, **h):
        out[f"{name} {y}"] = (y, dict(base, num_bedrooms=rooms, fam=[dict(people=f) if isinstance(f, list) else f for f in fams], **h))

    for y in (2015, 2016, 2017, 2020, 2021, 2024, 2025, 2026):
        add("NI single 1 spare", y, 2, [P("a", 45, **H)], region="NORTHERN_IRELAND")
        add("NI single protected 12000", y, 2, dict(people=[P("a", 45, **H)], housing_benefit_protected_social_rent=12000), region="NORTHERN_IRELAND")
    for y in (2015, 2016, 2017, 2024):
        add("GB single 1 spare", y, 2, [P("a", 45, **H)])
        add("other family joint tenant needs care 3 rooms", y, 3, [P("a", 45, **H)], dict(people=[P("b", 25, **C, **care)], liable_for_share_of_household_rent=True))
        add("non-dependant needs care 3 rooms", y, 3, [P("a", 45, **H)], [P("b", 25, **C, **care)])
        add("claimant and non-dep need care 4 rooms", y, 4, [P("a", 45, **H, **care)], [P("b", 25, **C, **care)])
        add("mixed-age couple 2 rooms", y, 2, [P("a", 55, **H), P("b", 72, **C)])
        add("foster 1 child 3 rooms", y, 3, [P("a", 45, **H), P("k", 8, is_looked_after_by_local_authority=True)])
        add("sanctuary", y, 2, dict(people=[P("a", 45, **H)], meets_sanctuary_scheme_exemption=True))
        add("son away on ops 2 rooms", y, 2, [P("a", 50, **H)], [P("b", 22, is_away_on_armed_forces_operations=True, **C)])
        add("student single 2 rooms", y, 2, [P("a", 22, current_education="TERTIARY", **H)])
    for y in (2021, 2022, 2023):
        add("sanctuary", y, 2, dict(people=[P("a", 45, **H)], meets_sanctuary_scheme_exemption=True))
        add("NI sanctuary", y, 2, dict(people=[P("a", 45, **H)], meets_sanctuary_scheme_exemption=True), region="NORTHERN_IRELAND")
    return out


def test_cases():
    known()
    rows = {n: run([h], y) for n, (y, h) in cases().items()}
    dump("cases", rows)


def test_same_unit_joint_tenant_care():
    """Parent and adult son, one benefit unit, both liable; son needs care."""
    from policyengine_uk import Simulation

    rows = {}
    for y in (2015, 2016, 2017, 2024):
        for rooms in (2, 3, 4):
            for who in ("none", "son", "both"):
                pe = {}
                for n, age in (("parent", 45), ("son", 25)):
                    pe[n] = {
                        "age": {y: age},
                        "is_claimant_or_partner": {y: n == "parent"},
                        "is_liable_for_household_rent": {y: True},
                        "meets_lha_overnight_care_condition": {y: who == "both" or who == n},
                    }
                s = {
                    "people": pe,
                    "benunits": {"b": {"members": ["parent", "son"]}},
                    "households": {"h": {"members": ["parent", "son"], "tenure_type": {y: "RENT_FROM_COUNCIL"}, "rent": {y: 9600}, "num_bedrooms": {y: rooms}}},
                }
                sim = Simulation(situation=s)
                rows[f"{y} {rooms} {who}"] = [round(float(sim.calculate(v, y)[0]), 2) for v in OUT[:2]]
    dump("same_unit", rows)
