"""Throwaway comparison of drawn homes with a count worked from the regulations. Not for merging."""

import hashlib
import json
import pathlib
import time
import itertools
from random import Random

import numpy as np
import pytest

try:
    from policyengine_uk.utils import social_rent  # noqa: F401

    NEW = True
except ImportError:
    NEW = False
OUT = pathlib.Path("/tmp/zzcheck-fifth")
YEARS = list(range(2015, 2031))
N = 175
# The weekly pay limit for permitted work.
LIMIT = {
    2015: 104,
    2016: 115.5,
    2017: 120,
    2018: 125.5,
    2019: 131.5,
    2020: 140,
    2021: 143,
    2022: 152,
    2023: 167,
    2024: 183.5,
}
SUPPORT = {
    2015: 36.20,
    2016: 36.20,
    2017: 36.55,
    2018: 37.65,
    2019: 38.55,
    2020: 39.20,
    2021: 39.40,
    2022: 40.60,
    2023: 44.70,
    2024: 47.70,
    2025: 48.50,
}
ADULT = {2020: 74.35, 2021: 74.70, 2022: 77.00, 2023: 84.80, 2024: 90.50, 2025: 92.05}
CHILD = {2020: 68.27, 2021: 68.60, 2022: 70.80, 2023: 77.78, 2024: 83.24, 2025: 84.66}
CARE = {
    2015: 62.10,
    2016: 62.10,
    2017: 62.70,
    2018: 64.60,
    2019: 66.15,
    2020: 67.25,
    2021: 67.60,
    2022: 69.70,
    2023: 76.75,
    2024: 81.90,
    2025: 83.30,
}
EDP1 = {
    2015: 15.75,
    2016: 15.75,
    2017: 15.90,
    2018: 16.40,
    2019: 16.80,
    2020: 17.10,
    2021: 17.20,
    2022: 17.75,
    2023: 19.55,
    2024: 20.85,
    2025: 21.20,
}
EDP2 = {
    2015: 22.60,
    2016: 22.60,
    2017: 22.85,
    2018: 23.55,
    2019: 24.10,
    2020: 24.50,
    2021: 24.60,
    2022: 25.35,
    2023: 27.90,
    2024: 29.75,
    2025: 30.25,
}
support = lambda y: SUPPORT.get(y, 50.35)
adult = lambda y: 73.10 if y < 2020 else ADULT.get(y, 95.55)
kid = lambda y: 66.90 if y < 2020 else CHILD.get(y, 87.88)


WRAC = {2020: 29.55, 2021: 29.70, 2022: 30.60, 2023: 33.70, 2024: 35.95, 2025: 36.55}
wrac = lambda y: 29.05 if y < 2020 else WRAC.get(y, 37.95)
LCW = {
    2020: 128.25,
    2021: 128.89,
    2022: 132.89,
    2023: 146.31,
    2024: 156.11,
    2025: 158.76,
}


# Whether only some limited capability is entered, which makes it false for the rest.
SOME = True
SEED = "some entered"


def draw(year, n=100):
    """The kinds of family whose award may lack something, 1,600 homes over the sixteen years."""
    r = Random(f"{SEED} {year}")
    homes = []
    for _ in range(n):
        kind = r.choice(
            ["sole"] * 6 + ["joint", "nondep", "young", "young", "joint young"]
        )
        uc = r.random() < 0.55
        if uc and "young" in kind:
            kind = "sole"
        fams = []
        for role in (
            ["tenant"]
            + ["tenant"] * ("joint" in kind)
            + ["nondep"] * ("nondep" in kind or "young" in kind)
        ):
            t = role == "tenant"
            couple = r.random() < (0.45 if t else 0)
            lead = dict(
                age=r.choice(
                    [
                        r.randint(19, 24),
                        r.randint(25, 62),
                        r.randint(25, 62),
                        r.randint(25, 62),
                    ]
                ),
                cp=True,
            )
            ps = [lead]
            if couple:
                ps.append(
                    dict(age=max(19, min(62, lead["age"] + r.randint(-4, 4))), cp=True)
                )
            if t and r.random() < 0.4:
                for _ in range(r.choice([1, 1, 2, 3])):
                    ps.append(
                        dict(
                            age=r.randint(3, 15),
                            kid=True,
                            placed=False,
                            own=r.random() < 0.1,
                            dis=r.choice(["", "", "dla", "low"]),
                        )
                    )
            for p in ps:
                p.update(
                    pay=0,
                    hours=0,
                    other=0,
                    liable=t and bool(p.get("cp")),
                    care=r.random() < 0.1,
                    male=r.random() < 0.5,
                    ca="",
                    award="",
                    ind=False,
                    esa="",
                    truth="",
                    loss=0,
                    dis=p.get("dis", ""),
                )
            if role == "nondep":
                if "young" in kind:
                    lead["age"], lead["young"] = (
                        r.randint(18, 24),
                        r.choice(["assessment", "assessment", "later", "support"]),
                    )
                else:
                    lead["pay"] = r.choice([0, 6000, 12000, 20000])
                    lead["hours"] = 30 if lead["pay"] else 0
                fams.append(dict(role=role, ps=ps, couple=False, credits=False))
                continue
            cps = [p for p in ps if p.get("cp")]
            who = r.choice(cps)
            what = r.choice(
                [
                    "esa",
                    "esa",
                    "older",
                    "older",
                    "credits",
                    "credits",
                    "ib",
                    "unclaimed carer",
                    "carer",
                    "pay",
                    "none",
                    "none",
                    "award",
                    "mixed",
                ]
            )
            if what == "mixed" and not (uc and couple and year >= 2020):
                what = "none"
            if what in ("esa", "older"):
                who["esa"] = (
                    "wrag" if what == "older" or r.random() < 0.6 else "support"
                )
                who["old"] = (
                    what == "older" and year >= 2018 and who["age"] >= year - 2017 + 16
                )
                who["ir"] = r.random() < 0.4
                who["ind"] = uc and r.random() < 0.4
            elif what == "credits":
                who["truth"] = "lcw"
                who["said"] = uc
                who["old"] = (
                    year >= 2018 and who["age"] >= year - 2017 + 16 and r.random() < 0.5
                )
            elif what == "ib":
                who["ib"] = r.choice(["ib", "sda"])
                who["truth"] = r.choice(["lcw", "wra", "wra"]) if uc else ""
            elif what in ("carer", "unclaimed carer"):
                who["ca"] = what
            elif what == "award":
                who["award"], who["ind"] = (
                    r.choice(["pip", "living", "afip"]),
                    r.random() < 0.6,
                )
            elif what == "mixed":
                older = cps[1]
                older["age"], older["award"] = (
                    r.randint(68, 80),
                    r.choice(["aa", "aa", "pip", "living"]),
                )
                older["truth"] = "lcw" if older["award"] == "pip" else "wra"
            if what == "pay" or r.random() < 0.5:
                worker = (
                    who
                    if what in ("credits", "carer", "unclaimed carer")
                    and r.random() < 0.5
                    else r.choice([p for p in cps if p["age"] < 66])
                )
                limited = worker["esa"] or worker["truth"] or worker.get("ib")
                worker["pay"], worker["hours"] = (
                    (r.choice([1500, 3000, 5000]), 8)
                    if limited
                    else (r.randint(4, 40) * 500, r.choice([10, 16, 30]))
                )
            if what == "credits" and not uc and r.random() < 0.5:
                who["pay"], who["hours"] = r.choice([3000, 5000]), 8
            lead["other"] = r.choice([0, 0, 0, 1000, 4000, 7000])
            fams.append(
                dict(
                    role=role,
                    ps=ps,
                    couple=couple,
                    credits=False,
                    said=r.random() < 0.5,
                    share=r.choice([0, 0, 0, 0, 0.9, 1.3]) if not uc else 0,
                )
            )
        for p in (p for fam in fams for p in fam["ps"]):
            p["loss"] = 0
        h = dict(
            fams=fams,
            uc=uc,
            nation=r.choice(
                ["ENGLAND"] * 5
                + ["SCOTLAND", "SCOTLAND", "WALES", "WALES", "NORTHERN_IRELAND"]
            ),
            tenure=r.choice(
                ["RENT_FROM_COUNCIL", "RENT_FROM_HA"] * 9 + ["RENT_PRIVATELY"]
            ),
            rent=r.randint(35, 130) * 100,
        )
        h["rooms"] = max(1, hb_need(h, 0, year) + r.choice([0, 1, 1, 1, 2, 2]))
        if not uc and "joint" in kind and r.random() < 0.5:
            # Joint tenants who enter unequal rents for their families.
            mine = round(h["rent"] * r.choice([0.2, 0.3, 0.4, 0.6, 0.7]))
            h["parts"] = [mine, h["rent"] - mine] + [0] * (len(fams) - 2)
        homes.append(h)
    return homes


def shared_rooms(kids):
    """The fewest bedrooms for (age, male) children who can share in twos."""
    best = len(kids)
    ok = [
        (a, b)
        for a, b in itertools.combinations(range(len(kids)), 2)
        if kids[a][1] == kids[b][1] or (kids[a][0] < 10 and kids[b][0] < 10)
    ]

    def go(i, used, pairs):
        nonlocal best
        best = min(best, len(kids) - pairs)
        for j in range(i, len(ok)):
            if not set(ok[j]) & used:
                go(j + 1, used | set(ok[j]), pairs + 1)

    go(0, set(), 0)
    return best


def hb_need(h, k, year):
    """Regulation B13(5) to (9)."""
    rooms, kids = 0, []
    for f, fam in enumerate(h["fams"]):
        rooms += 1
        for p in fam["ps"]:
            if p.get("cp") or (p.get("placed") and f == k):
                continue
            if p["age"] > 15 or p.get("own"):
                rooms += 1
            else:
                kids.append((p["age"], p["male"]))
    rooms += shared_rooms(kids)
    pair = lambda fam: any(p["care"] for p in fam["ps"] if p.get("cp"))
    claim = pair(h["fams"][k])
    others = sum(
        pair(fam)
        for f, fam in enumerate(h["fams"])
        if f != k and fam["role"] == "tenant"
    )
    others += sum(
        p["care"] and p["liable"]
        for fam in h["fams"]
        for p in fam["ps"]
        if not p.get("cp")
    )
    rest = any(
        pair(fam) for f, fam in enumerate(h["fams"]) if fam["role"] != "tenant"
    ) or any(
        p["care"] and not p["liable"]
        for fam in h["fams"]
        for p in fam["ps"]
        if not p.get("cp")
    )
    rooms += (claim or rest) + (others > 0) if year >= 2017 else claim + others
    return rooms + sum(
        any(p.get("placed") for p in fam["ps"])
        for fam in h["fams"]
        if fam["role"] == "tenant"
    )


def uc_need(h, k, year):
    """Schedule 4 paragraphs 9 to 12."""
    rooms, kids, care, foster = 1, [], False, False
    for f, fam in enumerate(h["fams"]):
        if fam["role"] == "lodger":
            continue
        for p in fam["ps"]:
            renter = f == k and p.get("cp")
            care |= p["care"] and (renter or year >= 2017)
            if p.get("placed"):
                foster = True
            elif not renter:
                if p["age"] > 15 or p.get("own"):
                    rooms += 1
                else:
                    kids.append((p["age"], p["male"]))
    return rooms + shared_rooms(kids) + care + foster


def left(rooms, need):
    return 1 if rooms <= need else 0.86 if rooms == need + 1 else 0.75


def premium(fam, year):
    """Schedule 3 paragraphs 12 to 15 and 21 to 26: whether the disability premium is
    due, and the weekly component with the enhanced premium, on the better choice of claimant."""
    cp = [p for p in fam["ps"] if p.get("cp")]
    best = (-1, False, 0)
    for c in cp:
        dp = (
            any(p["award"] or p.get("ib") for p in cp)
            and not c["esa"]
            and not c["truth"]
        )
        part = (
            0
            if dp
            else support(year)
            if any(p["esa"] == "support" for p in cp)
            else wrac(year)
            if (
                year <= 2017
                and any(p["esa"] == "wrag" or p["truth"] == "lcw" for p in cp)
            )
            or any(p.get("old") for p in cp)
            else 0
        )
        enhanced = (
            (EDP2.get(year, 31.1) if len(cp) > 1 else EDP1.get(year, 21.8))
            if c["esa"] == "support"
            and not any(p["award"] in ("living", "afip") for p in cp)
            else 0
        )
        best = max(
            best,
            (dp * (45 if len(cp) == 1 else 62) + part + enhanced, dp, part + enhanced),
        )
    return best[1], best[2]


def rented(h, f):
    """The rent that a family owes: what it enters, or its part by the tenants liable."""
    if "parts" in h:
        return h["parts"][f]
    liable = sum(p["liable"] for x in h["fams"] for p in x["ps"])
    return h["rent"] * sum(p["liable"] for p in h["fams"][f]["ps"]) / liable


def protected(h, fam):
    """The entered protection: a share of the family's part of the rent."""
    f = next(i for i, x in enumerate(h["fams"]) if x is fam)
    return round(fam.get("share", 0) * rented(h, f), 2)


def lcw_element(h, fam, year):
    """The element saved for an award from before 3 April 2017 (SI 2017/204 Schedule 2), one for the
    award, never beside the higher one, nor for a claimant who has the carer element (regs 27(4), 29(4))."""
    cp = [p for p in fam["ps"] if p.get("cp")]
    higher = any(
        p["esa"] == "support"
        or p["truth"] == "wra"
        or (p["ind"] and not p["esa"] and not p["truth"])
        for p in cp
    )
    return (
        12 * LCW.get(year, 126.11 if year < 2020 else 164.79)
        if h["uc"]
        and year >= 2018
        and not higher
        and any(p.get("old") and not p["ca"] for p in cp)
        else 0
    )


def situation(homes, year, right=False, units=None):
    s = {"people": {}, "benunits": {}, "households": {}}
    k = -1
    for i, h in enumerate(homes):
        everyone = []
        for f, fam in enumerate(h["fams"]):
            k += 1
            t = fam["role"] == "tenant"
            names = []
            cps = [p for p in fam["ps"] if p.get("cp")]
            for j, p in enumerate(fam["ps"]):
                name = f"p{i}_{f}_{j}"
                names.append(name)
                child = bool(p.get("kid"))
                ind = p["ind"]
                if right and not h["uc"] and p.get("cp"):
                    ind = j == 0 and premium(fam, year)[0]
                if right and h["uc"] and child:
                    ind = bool(p["dis"])
                if right and h["uc"] and p.get("cp") and not p["esa"]:
                    ind = ind and not p["truth"]
                award = p.get("dis") or p["award"]
                d = dict(
                    age=p["age"],
                    is_male=p["male"],
                    is_claimant_or_partner=bool(p.get("cp")),
                    is_household_head=f == 0 and j == 0,
                    is_benunit_head=j == 0,
                    is_liable_for_household_rent=p["liable"],
                    meets_lha_overnight_care_condition=p["care"],
                    is_child_who_cannot_share_bedroom=bool(p.get("own")),
                    is_looked_after_child=bool(p.get("placed")),
                    is_child_or_young_person_placed_with_family=bool(p.get("placed")),
                    is_child_or_qualifying_young_person_for_child_benefit=child,
                    employment_income=p["pay"],
                    self_employment_income=p.get("loss", 0),
                    hours_worked=p["hours"] * 52,
                    private_pension_income=p["other"],
                    esa_contrib_reported=0
                    if p.get("ir")
                    else round(
                        52
                        * (
                            adult(year)
                            + (
                                support(year)
                                if p["esa"] == "support"
                                else wrac(year)
                                if year <= 2017 or p.get("old")
                                else 0
                            )
                        ),
                        2,
                    )
                    if p["esa"]
                    else 0,
                    esa_includes_support_component="support"
                    in (p["esa"], p.get("young")),
                    carers_allowance_reported=(
                        CARE.get(year, 86.45) * 52
                        if p["ca"] == "carer"
                        else 1
                        if p["ca"]
                        else 0
                    ),
                    care_hours=35 if right and p["ca"] else 0,
                    is_blind=award == "blind",
                    dla_m_category="HIGHER" if award == "dla" else "NONE",
                    dla_sc_category="MIDDLE" if award == "low" else "NONE",
                    pip_m_category="STANDARD" if award == "pip" else "NONE",
                    pip_dl_category="ENHANCED" if award == "living" else "NONE",
                    armed_forces_independence_payment=7000 if award == "afip" else 0,
                    sda_reported=4500 if p.get("ib") == "sda" else 0,
                    incapacity_benefit_reported=5400 if p.get("ib") == "ib" else 0,
                    aa_category="HIGHER" if award == "aa" else "NONE",
                    esa_income_reported=(
                        round(
                            52
                            * (
                                adult(year)
                                + (
                                    support(year)
                                    if p["esa"] == "support"
                                    else wrac(year)
                                    if year <= 2017 or p.get("old")
                                    else 0
                                )
                            ),
                            2,
                        )
                        if p["esa"] and p.get("ir")
                        else 3000
                        if p.get("young")
                        else 0
                    ),
                    would_claim_carers_allowance=p["ca"] != "unclaimed carer",
                    is_disabled_for_benefits=bool(ind),
                    housing_benefit_reported=int(j == 0 and t and not h["uc"]),
                    child_tax_credit_reported=int(
                        j == 0 and fam["credits"] and not h["uc"]
                    ),
                    working_tax_credit_reported=int(
                        j == 0 and fam["credits"] and not h["uc"]
                    ),
                    rent_paid_as_lodger=3120
                    if fam["role"] == "lodger" and j == 0
                    else 0,
                )
                if right and h["uc"]:
                    d["uc_limited_capability_for_WRA"] = (
                        p["esa"] == "support"
                        or p["truth"] == "wra"
                        or (bool(ind) and not child and p["esa"] != "wrag")
                    )
                    d["uc_limited_capability_for_work"] = bool(
                        p["esa"] or p["truth"]
                    ) or (bool(ind) and not child)
                elif right:
                    d["uc_limited_capability_for_WRA"] = d[
                        "uc_limited_capability_for_work"
                    ] = bool(ind)
                elif SOME and h["uc"] and p.get("said"):
                    d["uc_limited_capability_for_work"] = True
                elif not SOME:
                    # The value the model works out itself, unless there is more to tell.
                    d["uc_limited_capability_for_work"] = bool(
                        p.get("said") or p["ind"]
                    )
                d["is_qualifying_young_person_for_universal_credit"] = False
                s["people"][name] = {a: {year: v} for a, v in d.items() if a in KNOWN}
            d = dict(
                benunit_rent=rented(h, f),
                would_claim_uc=h["uc"] and t,
                claims_universal_credit=h["uc"] and t,
                would_claim_uc_at_legacy_closure=False,
                would_claim_housing_benefit=t and not h["uc"],
                would_claim_pc=False,
            )
            if NEW and t and not h["uc"]:
                d["housing_benefit_protected_social_rent"] = protected(h, fam)
            work = [
                p
                for p in cps
                if p["pay"]
                and (p["esa"] or p["truth"] or p.get("ib"))
                and p["pay"] <= 52 * LIMIT.get(year, 195.5)
            ]
            if right:
                d["housing_benefit_has_main_phase_esa"] = len(cps) == 1 and bool(
                    cps[0]["esa"] or cps[0]["truth"]
                )
            if right or fam.get("said"):
                d["housing_benefit_permitted_work_disregard"] = (
                    work[0]["pay"] if work else 0
                )
            if not h["uc"]:
                d["housing_benefit_claimant_has_limited_capability_for_work"] = any(
                    p["esa"] or p["truth"] for p in cps[:1]
                ) or all(p["esa"] or p["truth"] for p in cps)
            for a, values in (units or {}).items():
                d[a] = float(values[k])
            s["benunits"][f"b{i}_{f}"] = dict(
                members=names, **{a: {year: v} for a, v in d.items()}
            )
            everyone += names
        d = dict(
            country=h["nation"],
            region="NORTH_EAST" if h["nation"] == "ENGLAND" else h["nation"],
            tenure_type=h["tenure"],
            rent=h["rent"],
            num_bedrooms=h["rooms"],
        )
        s["households"][f"h{i}"] = dict(
            members=everyone, **{a: {year: v} for a, v in d.items()}
        )
    return s


def known():
    from policyengine_uk import CountryTaxBenefitSystem

    return set(CountryTaxBenefitSystem().variables)


KNOWN = known()
E, U, HB, UC = (
    "housing_benefit_entitlement",
    "uc_housing_costs_element",
    "housing_benefit",
    "universal_credit",
)
FACTS = [
    "housing_benefit_non_dep_deductions",
    "housing_benefit_non_dep_deductions_claimant_exempt",
    "housing_benefit_applicable_income",
    "housing_benefit_applicable_amount",
    "housing_benefit_eligible",
    "uc_non_dep_deductions",
    "would_claim_uc_housing_costs_element",
    "housing_benefit_special_earnings_disregard_eligible",
    "housing_benefit_eligible_rent",
    "carer_premium",
    "housing_benefit_on_passporting_benefit",
]


MORE = [
    "benefit_cap_reduction",
    "warm_home_discount",
    "best_start_foods",
    "working_tax_credit",
    "child_tax_credit",
    "income_support",
    "pension_credit",
    "council_tax_reduction",
    "council_tax_benefit",
    "winter_fuel_allowance",
    "winter_heating_payment",
    "free_school_meals",
    "income_tax",
    "national_insurance",
    "maintenance_loan",
]


def calc(s, year, monkeypatch, mode=""):
    from policyengine_uk import Simulation

    with monkeypatch.context() as m:
        sim = Simulation(situation=s)
        if NEW and mode:
            for name in (E, U):
                for formula in sim.tax_benefit_system.variables[name].formulas.values():
                    if (
                        mode == "main"
                        and "rent_after_size_criteria" in formula.__globals__
                    ):
                        m.setitem(
                            formula.__globals__,
                            "rent_after_size_criteria",
                            lambda b, p, q, rent, social, *, uc: rent,
                        )
                    if mode == "bare" and name == E:
                        for helper in (
                            "_income_reduces_award",
                            "_non_dependant_deduction_may_be_too_high",
                        ):
                            assert helper in formula.__globals__
                        m.setitem(
                            formula.__globals__,
                            "_income_reduces_award",
                            lambda excess: np.zeros(excess.shape, dtype=bool),
                        )
                        m.setitem(
                            formula.__globals__,
                            "_non_dependant_deduction_may_be_too_high",
                            lambda b, p, q: np.zeros(b.count, dtype=bool),
                        )
                    if mode == "bare" and name == U:
                        assert "_may_lack_an_element" in formula.__globals__
                        m.setitem(
                            formula.__globals__,
                            "_may_lack_an_element",
                            lambda b, p: np.zeros(b.count, dtype=bool),
                        )
        out = {
            n: np.array(sim.calculate(n, year), dtype=float)
            for n in [E, U, HB, UC] + FACTS
        }
        if mode in ("main", "") and NEW:
            out["more"] = {
                n: np.array(sim.calculate(n, year), dtype=float) for n in MORE
            }
        out["each"] = np.array(
            sim.calculate("household_benefits_individual_non_dep_deduction", year),
            dtype=float,
        )
        return out


def split(homes, each, exempt, year):
    """Regulation 74: each non-dependant's deduction by the claims' shares of the rent."""
    out, j = [], 0
    for h in homes:
        weekly = []
        for fam in h["fams"]:
            mine = each[j : j + len(fam["ps"])] / 52
            j += len(fam["ps"])
            cp = [v for v, p in zip(mine, fam["ps"]) if p.get("cp")]
            if fam["role"] == "nondep":
                weekly.append(
                    0
                    # No award of income-related ESA is left from 2027-28.
                    if fam["ps"][0].get("young") == "assessment" and year < 2027
                    else max(cp)
                )
            if fam["role"] != "lodger":
                weekly += [
                    v
                    for v, p in zip(mine, fam["ps"])
                    if not p.get("cp") and not p["liable"]
                ]
        for f in range(len(h["fams"])):
            share = rented(h, f) / h["rent"]
            out.append(
                0
                if exempt[len(out)]
                else 52
                * sum(np.floor(v * share * 100 + 0.5000001) / 100 for v in weekly)
            )
    return out


def by_law(homes, year, monkeypatch):
    first = calc(situation(homes, year, True), year, monkeypatch, "")
    fams = [(h, f) for h in homes for f in range(len(h["fams"]))]
    carer = [
        any(p["ca"] == "carer" and p["pay"] for p in h["fams"][f]["ps"])
        for h, f in fams
    ]
    esa = [any(p["esa"] or p["truth"] for p in h["fams"][f]["ps"]) for h, f in fams]
    special = [
        bool(a) or b or c
        for a, b, c in zip(
            first["housing_benefit_special_earnings_disregard_eligible"], carer, esa
        )
    ]
    units = {"housing_benefit_special_earnings_disregard_eligible": special}
    if year >= 2018:
        units["uc_LCW_element"] = [lcw_element(h, h["fams"][f], year) for h, f in fams]
    facts = calc(situation(homes, year, True, units), year, monkeypatch, "")
    ded = split(
        homes,
        facts["each"],
        facts["housing_benefit_non_dep_deductions_claimant_exempt"],
        year,
    )
    hb, uc = [], []
    for k, (h, f) in enumerate(fams):
        fam = h["fams"][f]
        t = fam["role"] == "tenant"
        social = h["tenure"] in ("RENT_FROM_COUNCIL", "RENT_FROM_HA") and t
        cut = social and h["nation"] != "NORTHERN_IRELAND"
        liable = sum(p["liable"] for x in h["fams"] for p in x["ps"])
        share = rented(h, f)
        if not social or not facts["housing_benefit_eligible"][k]:
            hb.append(facts[E][k])
        else:
            old = any(p.get("cp") and p["age"] >= 67 for p in fam["ps"])
            kids = sum(bool(p.get("kid") and not p["placed"]) for p in fam["ps"])
            aa = facts["housing_benefit_applicable_amount"][k] + 52 * (
                kid(year) * (min(kids, 2) if 2017 <= year <= 2025 else kids)
                + (0 if old else premium(fam, year)[1])
            )
            rent = share * (
                left(h["rooms"], hb_need(h, f, year)) if cut and not old else 1
            )
            if cut and not old:
                rent = max(rent, protected(h, fam))
            award = (
                rent
                - ded[k]
                - 0.65 * max(0, facts["housing_benefit_applicable_income"][k] - aa)
            )
            hb.append(award if award >= 26 else 0)
        if not social or not facts["would_claim_uc_housing_costs_element"][k]:
            uc.append(facts[U][k])
        else:
            sole = liable == sum(p["liable"] for p in fam["ps"] if p.get("cp"))
            uc.append(
                max(
                    0,
                    share
                    * (left(h["rooms"], uc_need(h, f, year)) if cut and sole else 1)
                    - facts["uc_non_dep_deductions"][k],
                )
            )
    units.update({E: hb, U: uc})
    out = calc(situation(homes, year, True, units), year, monkeypatch, "")
    return out, facts, ded


def tell(h):
    def one(p):
        return f"{p['age']}{'kid' if p.get('kid') else 'grown' if p.get('grown') else ''}{'/L' if p['liable'] else ''}{'/care' if p['care'] else ''}{'/placed' if p.get('placed') else ''}{''.join('/%s=%s' % (n, p[n]) for n in ('truth', 'said', 'old', 'ir', 'ib', 'young') if p.get(n))}{'/pay%d' % p['pay'] if p['pay'] else ''}{'/esa-' + p['esa'] if p['esa'] else ''}{'/CA' if p['ca'] else ''}{'/' + (p.get('dis') or p['award']) if p.get('dis') or p['award'] else ''}{'+ind' if p['ind'] else ''}{'/other%d' % p['other'] if p['other'] else ''}"

    return (
        f"{h['nation'][:3]} {'UC' if h['uc'] else 'HB'} rent {h['rent']} rooms {h['rooms']} protected {[fam.get('share', 0) for fam in h['fams']]} "
        + " | ".join(
            fam["role"] + ":" + ",".join(map(one, fam["ps"])) for fam in h["fams"]
        )
    )


@pytest.mark.parametrize("year", YEARS)
def test_drawn(year, monkeypatch):
    homes = draw(year)
    fams = [(i, f) for i, h in enumerate(homes) for f in range(len(h["fams"]))]
    main = calc(situation(homes, year), year, monkeypatch, "main")
    digest = hashlib.sha1(
        b"".join(np.round(main[n], 2).astype("<f8").tobytes() for n in (E, U, HB, UC))
    ).hexdigest()[:10]
    lines = [f"@{year} homes {len(homes)} fams {len(fams)} main {digest}"]
    if NEW:
        now = calc(situation(homes, year), year, monkeypatch, "")
        bare = calc(situation(homes, year), year, monkeypatch, "bare")
        law, facts, ded = by_law(homes, year, monkeypatch)
        pay = lambda x: x[HB] + x[UC]
        d0, d1, d2 = (abs(pay(x) - pay(law)) for x in (main, now, bare))
        moved = [k for k in range(len(fams)) if abs(pay(now)[k] - pay(main)[k]) > 0.005]
        worse, tags = [k for k in moved if d1[k] > d0[k] + 0.03], {}
        for k in worse:
            h, fam = homes[fams[k][0]], homes[fams[k][0]]["fams"][fams[k][1]]
            cp = [p for p in fam["ps"] if p.get("cp")]
            t = []
            if h["uc"]:
                t += ["UC child award"] * any(
                    p.get("dis") and not p.get("placed") for p in fam["ps"]
                ) + ["UC ESA " + p["esa"] for p in cp if p["esa"]]
            else:
                t += ["carer pay"] * any(
                    p["ca"] == "carer" and p["pay"] for p in cp
                ) + ["ESA pay"] * any(p["esa"] and p["pay"] for p in cp)
                t += ["ESA under 25"] * (
                    len(cp) == 1 and cp[0]["age"] < 25 and bool(cp[0]["esa"])
                )
                t += ["split"] * bool(abs(ded[k] - now[FACTS[0]][k]) > 0.6)
                t += ["child"] * any(
                    p.get("kid") and not p["placed"] for p in fam["ps"]
                )
            tags.setdefault("+".join(t) or "OTHER", []).append(k)
        whole = {}
        for k in range(len(fams)):
            for n, x in (("m", main), ("n", now), ("l", law)):
                whole.setdefault(fams[k][0], {"m": 0, "n": 0, "l": 0})[n] += pay(x)[k]
        movedhomes = {fams[k][0] for k in moved}
        wh = [
            i
            for i, v in whole.items()
            if i in movedhomes and abs(v["n"] - v["l"]) > abs(v["m"] - v["l"]) + 0.03
        ]
        kept = [k for k in range(len(fams)) if abs(now[HB][k] - bare[HB][k]) > 0.005]
        nearer = [k for k in kept if d2[k] + 0.03 < d1[k]]
        uckept = [k for k in range(len(fams)) if abs(now[UC][k] - bare[UC][k]) > 0.005]
        ucnear = [k for k in uckept if d2[k] + 0.03 < d1[k]]
        ucexact = [k for k in ucnear if d2[k] < 0.06]
        exact = [k for k in nearer if d2[k] < 0.06]
        same = [k for k in moved if d1[k] < 0.06]
        lines[0] += (
            f" | moved {len(moved)} fams in {len({fams[k][0] for k in moved})} homes, exactly by law now {len(same)} | FURTHER {len(worse)} fams, {len(wh)} whole homes | guard keeps {len(kept)}, cut nearer {len(nearer)}, cut exact {len(exact)}"
        )
        bad = [
            k
            for k in moved
            if homes[fams[k][0]]["nation"] == "NORTHERN_IRELAND"
            or homes[fams[k][0]]["tenure"] in ("RENT_PRIVATELY", "OWNED_OUTRIGHT")
        ]
        lines[0] += f" | must not move {len(bad)}"
        for name, ks in sorted(tags.items()):
            ks.sort(key=lambda k: d0[k] - d1[k])
            lines.append(f"  T {name}: {len(ks)} max {d1[ks[0]] - d0[ks[0]]:.2f}")
            for k in ks[: 4 if name == "OTHER" else 1]:
                lines.append(
                    f"    fam {fams[k][1]} main {pay(main)[k]:.2f} now {pay(now)[k]:.2f} law {pay(law)[k]:.2f} inc {now[FACTS[2]][k]:.0f}/{facts[FACTS[2]][k]:.0f} aa {now[FACTS[3]][k]:.0f}/{facts[FACTS[3]][k]:.0f} ded {now[FACTS[0]][k]:.2f}/{ded[k]:.2f} :: {tell(homes[fams[k][0]])}"
                )
        for k in exact[:2]:
            lines.append(
                f"  X fam {fams[k][1]} main {pay(main)[k]:.2f} now {pay(now)[k]:.2f} law {pay(law)[k]:.2f} :: {tell(homes[fams[k][0]])}"
            )
        off = [
            k
            for k in moved
            if d1[k] >= 0.06
            and k not in worse
            and homes[fams[k][0]]["uc"]
            and not any(
                p.get("dis") or p["esa"]
                for p in homes[fams[k][0]]["fams"][fams[k][1]]["ps"]
            )
        ]
        for k in off[:2]:
            lines.append(
                f"  O fam {fams[k][1]} main {pay(main)[k]:.2f} now {pay(now)[k]:.2f} law {pay(law)[k]:.2f} :: {tell(homes[fams[k][0]])}"
            )
    data = (
        dict(
            line=lines[0],
            tags={
                n: [
                    (
                        float(d1[k] - d0[k]),
                        f"{year} fam {fams[k][1]} main {pay(main)[k]:.2f} now {pay(now)[k]:.2f} law {pay(law)[k]:.2f} inc {now[FACTS[2]][k]:.0f}/{facts[FACTS[2]][k]:.0f} aa {now[FACTS[3]][k]:.0f}/{facts[FACTS[3]][k]:.0f} ded {now[FACTS[0]][k]:.0f}/{ded[k]:.0f} {tell(homes[fams[k][0]])}",
                    )
                    for k in ks
                ]
                for n, ks in tags.items()
            },
        )
        if NEW
        else dict(line=lines[0], tags={})
    )
    if NEW:
        data["moves"] = {}
        for n in [E, U, HB, UC] + MORE:
            a, b = (main[n], now[n]) if n in main else (main["more"][n], now["more"][n])
            d = (b - a)[abs(b - a) > 0.005]
            if len(d):
                if n in (E, "warm_home_discount"):
                    at = np.argsort(b - a)[: 1 if n == E else 4]
                    for w in at:
                        if a[w] - b[w] > 0.005:
                            i = (
                                fams[w][0]
                                if n == E
                                else int(w)
                                if len(a) == len(homes)
                                else -1
                            )
                            ks = [k for k in range(len(fams)) if fams[k][0] == i]
                            data.setdefault("ends", []).append(
                                (
                                    float(a[w] - b[w]),
                                    f"{n} {year} {a[w]:.2f} to {b[w]:.2f} unit {w} of {len(a)}; HB main {main[HB][ks].round(2)} now {now[HB][ks].round(2)} UC main {main[UC][ks].round(2)} now {now[UC][ks].round(2)} {tell(homes[i])}",
                                )
                            )
                data["moves"][n] = [
                    int((d > 0).sum()),
                    int((d < 0).sum()),
                    float(max(0, d.max())),
                    float(max(0, -d.min())),
                ]
        older = [k for k in moved if year >= 2018 and homes[fams[k][0]]["uc"]]
        lcw = 12 * LCW.get(year, 126.11 if year < 2020 else 164.79)
        data["older"] = [
            len(older),
            sum(
                bool(
                    abs(pay(now)[k] - pay(law)[k] - lcw)
                    > abs(pay(main)[k] - pay(law)[k] - lcw) + 0.03
                )
                for k in older
            ),
        ]
        kinds = {}
        for k in range(len(fams)):
            h = homes[fams[k][0]]
            fam = h["fams"][fams[k][1]]
            cp = [p for p in fam["ps"] if p.get("cp")]
            if fam["role"] != "tenant":
                continue
            kind = ("UC " if h["uc"] else "HB ") + (
                "unequal rents"
                if "parts" in h
                else "young nondep"
                if any(p.get("young") for x in h["fams"] for p in x["ps"])
                else "older ESA"
                if any(p["esa"] and p.get("old") for p in cp)
                else "ESA"
                if any(p["esa"] for p in cp)
                else "IB or SDA"
                if any(p.get("ib") for p in cp)
                else "mixed age"
                if any(p["age"] > 66 for p in cp)
                else "credits"
                if any(p["truth"] for p in cp)
                else next((p["ca"] for p in cp if p["ca"]), "")
                or ("disabled child" if any(p["dis"] for p in fam["ps"]) else "nothing")
            )
            c = kinds.setdefault(kind, [0, 0, 0, 0, 0, 0])
            c[0] += 1
            c[1] += k in set(moved)
            c[2] += k in set(moved) and d1[k] < 0.06
            c[3] += k in set(worse)
            c[4] += abs(pay(now)[k] - pay(bare)[k]) > 0.005
            c[5] += abs(pay(now)[k] - pay(bare)[k]) > 0.005 and d2[k] + 0.03 < d1[k]
        data["kinds"] = kinds
        data["barefar"] = [
            int(sum(d2[k] > d0[k] + 0.03 for k in kept)),
            int(sum(d2[k] > d0[k] + 0.03 for k in uckept)),
        ]
        data["hbmoved"] = sum(not homes[fams[k][0]]["uc"] for k in moved)
        data["sum"] = [
            len(homes),
            len(fams),
            len(moved),
            len(movedhomes),
            len(same),
            len(worse),
            len(wh),
            len(kept),
            len(nearer),
            len(exact),
            len(bad),
            len(uckept),
            len(ucnear),
            len(ucexact),
        ]
        data["wh"] = [
            f"{year} "
            + " / ".join(
                f"{pay(main)[k]:.2f} {pay(now)[k]:.2f} {pay(law)[k]:.2f}"
                for k in range(len(fams))
                if fams[k][0] == i
            )
            + " "
            + tell(homes[i])
            for i in wh
            if not any(fams[k][0] == i for k in worse)
        ]
        data["near"] = [
            f"{year} main {pay(main)[k]:.2f} cut {pay(bare)[k]:.2f} law {pay(law)[k]:.2f} {tell(homes[fams[k][0]])}"
            for k in nearer
        ]
        data["wrong"] = [
            f"{year} fam {fams[k][1]} main {pay(main)[k]:.2f} now {pay(now)[k]:.2f} law {pay(law)[k]:.2f} E {now[E][k]:.2f}/{law[E][k]:.2f} U {now[U][k]:.2f}/{law[U][k]:.2f} ded {now[FACTS[0]][k]:.0f}/{ded[k]:.0f} {tell(homes[fams[k][0]])}"
            for k in moved
            if d1[k] >= 0.06 and k not in worse and k not in kept
        ]
    OUT.mkdir(exist_ok=True)
    (OUT / f"{year}.tmp").write_text(json.dumps(data, default=lambda x: x.item()))
    (OUT / f"{year}.tmp").rename(OUT / f"{year}.json")


def test_zreport():
    end = time.time() + 1000
    while time.time() < end and len(list(OUT.glob("*.json"))) < len(YEARS):
        time.sleep(3)
    got = {
        y: json.loads((OUT / f"{y}.json").read_text())
        for y in YEARS
        if (OUT / f"{y}.json").exists()
    }
    lines = [
        f"@REPORT years {len(got)} main "
        + " ".join(d["line"].split("main ")[1][:6] for d in got.values())
    ]
    if NEW:
        lines.append(
            "homes fams moved movedhomes exactnow FURTHER wholehomes kept cutnearer cutexact mustnot | UC kept nearer exact "
            + str([sum(d["sum"][j] for d in got.values()) for j in range(14)])
        )
        lines.append("further by year " + str({y: d["sum"][5] for y, d in got.items()}))
        for n in [E, U, HB, UC] + MORE:
            v = {y: d["moves"][n] for y, d in got.items() if n in d["moves"]}
            if v:
                lines.append(
                    f"M {n}: more {sum(x[0] for x in v.values())} less {sum(x[1] for x in v.values())} rise {max(x[2] for x in v.values()):.2f} fall {max(x[3] for x in v.values()):.2f} years {list(v)}"
                )
            else:
                lines.append(f"M {n}: none")
        ends = sorted(
            (tuple(x) for d in got.values() for x in d.get("ends", [])), reverse=True
        )
        lines += [
            "   " + x[1][:420]
            for x in ends[:3] + [x for x in ends if x[1].startswith("warm")][:4]
        ]
        kinds = {}
        for d in got.values():
            for n, c in d["kinds"].items():
                kinds[n] = [a + b for a, b in zip(kinds.get(n, [0] * 6), c)]
        lines.append(
            "by kind: families, moved, at law, further, kept, kept though the cut is nearer"
        )
        lines += [f"K {n}: {c}" for n, c in sorted(kinds.items())]
        lines.append(
            f"kept that the cut alone would take further from law than main, HB and UC {[sum(d['barefar'][j] for d in got.values()) for j in range(2)]}"
        )
        lines.append(
            f"HB families moved {sum(d['hbmoved'] for d in got.values())}; UC moved from 2018-19 and further if the ESA dates from before April 2017 {[sum(d['older'][j] for d in got.values()) for j in range(2)]}"
        )
        tags = {}
        for d in got.values():
            for n, v in d["tags"].items():
                tags.setdefault(n, []).extend(map(tuple, v))
        for n, v in sorted(tags.items(), key=lambda t: -len(t[1])):
            v.sort(reverse=True)
            lines.append(f"T {n}: {len(v)} max {v[0][0]:.2f}")
            lines += [
                "   " + x[1][:380]
                for x in v[: 5 if n in ("OTHER", "child", "split") else 1]
            ]
        for key, m in (("wh", 5), ("near", 4), ("wrong", 8)):
            v = [x for d in got.values() for x in d[key]]
            lines.append(f"{key} {len(v)}")
            lines += ["   " + x[:380] for x in v[:: max(1, len(v) // m)][:m]]
    pytest.fail("\n".join(lines), pytrace=False)
