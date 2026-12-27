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
OUT = pathlib.Path("/tmp/zzcheck-third")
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


def draw(year, n=None):
    """Homes with work-related ESA only: 1,500 over the sixteen years."""
    r = Random(f"work-related {year}")
    homes = []
    for _ in range(94 if year < 2027 else 93):
        couple = r.random() < 0.5
        ages = [r.choice([r.randint(19, 24), r.randint(25, 62), r.randint(25, 62)])]
        ps = [dict(age=ages[0], cp=True)]
        if couple:
            ps.append(dict(age=max(19, min(62, ages[0] + r.randint(-4, 4))), cp=True))
        for p in ps:
            p.update(
                pay=0,
                hours=0,
                other=0,
                liable=True,
                care=r.random() < 0.1,
                male=r.random() < 0.5,
                ca="",
                award="",
                ind=False,
                esa="",
            )
        who = r.choice(ps)
        who["esa"] = "wrag"
        uc = r.random() < 0.3
        # Half of the later Housing Benefit awards date from before 3 April 2017.
        who["old"] = (
            not uc
            and year >= 2018
            and who["age"] >= year - 2017 + 16
            and r.random() < 0.5
        )
        if couple and r.random() < 0.15:
            for p in ps:
                p["esa"] = "wrag"
                p["old"] = who["old"]
        works = r.choice(
            ["nobody", "holder", "partner", "partner"]
            if couple
            else ["nobody", "holder"]
        )
        if works == "holder":
            who["pay"], who["hours"] = r.choice([1500, 3000, 4000, 5000]), 8
        elif works == "partner" and not all(p["esa"] for p in ps):
            other = next(p for p in ps if p is not who)
            other["pay"], other["hours"] = (
                r.choice([3000, 7000, 9000, 12000, 18000]),
                15,
            )
        ps[0]["other"] = r.choice([0, 0, 500, 1500, 3000])
        h = dict(
            fams=[dict(role="tenant", ps=ps, couple=couple, credits=False)],
            uc=uc,
            nation=r.choice(
                ["ENGLAND"] * 5
                + ["SCOTLAND", "SCOTLAND", "WALES", "WALES", "NORTHERN_IRELAND"]
            ),
            tenure=r.choice(["RENT_FROM_COUNCIL", "RENT_FROM_HA"]),
            rent=r.randint(25, 120) * 100,
        )
        h["rooms"] = hb_need(h, 0, year) + r.choice([0, 1, 1, 1, 2, 2])
        homes.append(h)
    return homes


def draw_mixed(year, n=N):
    r = Random(f"check {year}")
    homes = []
    for _ in range(n):
        kind = r.choice(
            ["sole"] * 6 + ["joint"] * 2 + ["nondep", "lodger", "joint nondep"]
        )
        fams = []
        for role in (
            ["tenant"]
            + ["tenant"] * ("joint" in kind)
            + ["nondep"] * ("nondep" in kind)
            + ["lodger"] * (kind == "lodger")
        ):
            t = role == "tenant"
            couple = r.random() < 0.35
            old = t and r.random() < 0.12
            lead = dict(
                age=r.randint(70, 84)
                if old
                else r.choice(
                    [
                        r.randint(19, 24),
                        r.randint(25, 60),
                        r.randint(25, 60),
                        r.randint(25, 60),
                    ]
                ),
                cp=True,
            )
            ps = [lead]
            if couple:
                ps.append(
                    dict(
                        age=70
                        if old or r.random() < 0.05
                        else max(19, min(62, lead["age"] + r.randint(-4, 4))),
                        cp=True,
                    )
                )
            if t and r.random() < 0.45:
                for _ in range(r.choice([1, 1, 2, 3])):
                    ps.append(
                        dict(
                            age=r.randint(0, 15),
                            kid=True,
                            placed=r.random() < 0.07,
                            own=r.random() < 0.1,
                            dis=r.choice(["", "", "", "dla", "low"]),
                        )
                    )
            if t and lead["age"] >= 45 and r.random() < 0.4:
                ps.append(
                    dict(
                        age=r.randint(20, 26),
                        grown=True,
                        liable=r.random() < 0.5,
                        pay=r.choice([0, 9000, 14000, 26000]),
                    )
                )
            for p in ps:
                p.setdefault("pay", 0)
                p["liable"] = t if p.get("cp") else p.get("liable", False)
                p["care"] = r.random() < (0.05 if p.get("kid") else 0.2)
                p["male"] = r.random() < 0.5
                p["ca"] = p["esa"] = p["award"] = ""
                p["other"] = p["hours"] = 0
                p["ind"] = False
            if role != "tenant":
                lead["pay"] = r.choice([0, 6000, 12000, 20000, 31000])
            elif not old:
                what = r.choice(
                    [
                        "pay",
                        "pay",
                        "none",
                        "esa",
                        "esa",
                        "carer",
                        "loss",
                        "award",
                        "award",
                    ]
                )
                who = r.choice(
                    [p for p in ps if p.get("cp") and p["age"] < 66] or [lead]
                )
                if what == "pay":
                    lead["pay"], lead["hours"] = (
                        r.randint(4, 50) * 500,
                        r.choice([10, 16, 24, 30, 37]),
                    )
                elif what == "esa":
                    who["esa"] = r.choice(["support", "wrag"])
                    lead["other"] = r.choice([0, 0, 1000, 2500, 5000])
                    if r.random() < 0.3:
                        who["pay"], who["hours"] = r.choice([1500, 3000, 5000]), 8
                elif what == "carer":
                    who["ca"] = True
                    if r.random() < 0.6:
                        who["pay"], who["hours"] = r.choice([2000, 4000, 5500]), 10
                    else:
                        lead["other"] = r.choice([0, 2000, 6000])
                elif what == "loss":
                    lead["loss"] = -r.randint(1, 50) * 100
                    lead["other"] = r.choice([0, 3000, 9000])
                elif what == "award":
                    who["award"], who["ind"] = (
                        r.choice(["dla", "pip", "living", "blind", "afip", "sda"]),
                        r.random() < 0.45,
                    )
                    lead["other"] = r.choice([0, 0, 4000, 8000])
                    if r.random() < 0.4:
                        lead["pay"], lead["hours"] = (
                            r.randint(4, 40) * 500,
                            r.choice([10, 16, 24, 30]),
                        )
                if what == "esa" and r.random() < 0.2:
                    who["award"], who["ind"] = (
                        r.choice(["pip", "living"]),
                        r.random() < 0.4,
                    )
            fams.append(
                dict(
                    role=role,
                    ps=ps,
                    couple=couple,
                    credits=t
                    and year <= 2024
                    and any(p.get("kid") for p in ps)
                    and r.random() < 0.5,
                )
            )
        for p in (p for fam in fams for p in fam["ps"]):
            if p.get("dis") == "dla" and p["age"] < 3:
                p["dis"] = ""  # the mobility component starts at three
        h = dict(
            fams=fams,
            uc=r.random() < 0.4,
            nation=r.choice(
                ["ENGLAND"] * 5
                + ["SCOTLAND", "SCOTLAND", "WALES", "WALES", "NORTHERN_IRELAND"]
            ),
            tenure=r.choice(
                ["RENT_FROM_COUNCIL", "RENT_FROM_HA"] * 9
                + ["RENT_PRIVATELY", "OWNED_OUTRIGHT"]
            ),
            rent=r.choice([r.randint(35, 130) * 100, r.randint(70, 220) * 52]),
        )
        need = hb_need(h, 0, year)
        h["rooms"] = max(1, need + r.choice([-1, 0, 0, 1, 1, 1, 2, 2, 3]))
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
        dp = any(p["award"] for p in cp) and not c["esa"]
        part = (
            0
            if dp
            else support(year)
            if any(p["esa"] == "support" for p in cp)
            else wrac(year)
            if (year <= 2017 and any(p["esa"] == "wrag" for p in cp))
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
                    esa_contrib_reported=round(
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
                    esa_includes_support_component=p["esa"] == "support",
                    carers_allowance_reported=CARE.get(year, 86.45) * 52
                    if p["ca"]
                    else 0,
                    is_blind=award == "blind",
                    dla_m_category="HIGHER" if award == "dla" else "NONE",
                    dla_sc_category="MIDDLE" if award == "low" else "NONE",
                    pip_m_category="STANDARD" if award == "pip" else "NONE",
                    pip_dl_category="ENHANCED" if award == "living" else "NONE",
                    armed_forces_independence_payment=7000 if award == "afip" else 0,
                    sda_reported=4500 if award == "sda" else 0,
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
                    d["uc_limited_capability_for_WRA"] = p["esa"] == "support" or (
                        bool(ind) and not child and p["esa"] != "wrag"
                    )
                    d["uc_limited_capability_for_work"] = bool(p["esa"]) or (
                        bool(ind) and not child
                    )
                elif right:
                    d["uc_limited_capability_for_WRA"] = d[
                        "uc_limited_capability_for_work"
                    ] = bool(ind)
                d["is_qualifying_young_person_for_universal_credit"] = False
                s["people"][name] = {a: {year: v} for a, v in d.items() if a in KNOWN}
            d = dict(
                would_claim_uc=h["uc"] and t,
                claims_universal_credit=h["uc"] and t,
                would_claim_uc_at_legacy_closure=False,
                would_claim_housing_benefit=t and not h["uc"],
                would_claim_pc=False,
            )
            if right:
                d["housing_benefit_has_main_phase_esa"] = len(cps) == 1 and bool(
                    cps[0]["esa"]
                )
                work = [
                    p
                    for p in cps
                    if p["pay"]
                    and (
                        p["esa"]
                        or p["award"] == "sda"
                        and p["pay"] <= 52 * LIMIT.get(year, 195.5)
                    )
                ]
                d["housing_benefit_permitted_work_disregard"] = (
                    work[0]["pay"] if work else 0
                )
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


def split(homes, each, exempt):
    """Regulation 74: each non-dependant's deduction by the claims' shares of the rent."""
    out, j = [], 0
    for h in homes:
        weekly = []
        for fam in h["fams"]:
            mine = each[j : j + len(fam["ps"])] / 52
            j += len(fam["ps"])
            cp = [v for v, p in zip(mine, fam["ps"]) if p.get("cp")]
            if fam["role"] == "nondep":
                weekly.append(max(cp))
            if fam["role"] != "lodger":
                weekly += [
                    v
                    for v, p in zip(mine, fam["ps"])
                    if not p.get("cp") and not p["liable"]
                ]
        everyone = sum(p["liable"] for fam in h["fams"] for p in fam["ps"])
        for fam in h["fams"]:
            share = sum(p["liable"] for p in fam["ps"] if p.get("cp")) / everyone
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
    carer = [any(p["ca"] and p["pay"] for p in h["fams"][f]["ps"]) for h, f in fams]
    esa = [any(p["esa"] for p in h["fams"][f]["ps"]) for h, f in fams]
    special = [
        bool(a) or b or c
        for a, b, c in zip(
            first["housing_benefit_special_earnings_disregard_eligible"], carer, esa
        )
    ]
    units = {"housing_benefit_special_earnings_disregard_eligible": special}
    facts = calc(situation(homes, year, True, units), year, monkeypatch, "")
    ded = split(
        homes,
        facts["each"],
        facts["housing_benefit_non_dep_deductions_claimant_exempt"],
    )
    hb, uc = [], []
    for k, (h, f) in enumerate(fams):
        fam = h["fams"][f]
        t = fam["role"] == "tenant"
        social = h["tenure"] in ("RENT_FROM_COUNCIL", "RENT_FROM_HA") and t
        cut = social and h["nation"] != "NORTHERN_IRELAND"
        liable = sum(p["liable"] for x in h["fams"] for p in x["ps"])
        share = h["rent"] * sum(p["liable"] for p in fam["ps"] if p.get("cp")) / liable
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
        return f"{p['age']}{'kid' if p.get('kid') else 'grown' if p.get('grown') else ''}{'/L' if p['liable'] else ''}{'/care' if p['care'] else ''}{'/placed' if p.get('placed') else ''}{'/pay%d' % p['pay'] if p['pay'] else ''}{'/esa-' + p['esa'] if p['esa'] else ''}{'/CA' if p['ca'] else ''}{'/' + (p.get('dis') or p['award']) if p.get('dis') or p['award'] else ''}{'+ind' if p['ind'] else ''}{'/other%d' % p['other'] if p['other'] else ''}"

    return (
        f"{h['nation'][:3]} {'UC' if h['uc'] else 'HB'} rent {h['rent']} rooms {h['rooms']} "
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
                t += ["carer pay"] * any(p["ca"] and p["pay"] for p in cp) + [
                    "ESA pay"
                ] * any(p["esa"] and p["pay"] for p in cp)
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


def hand(
    year,
    person,
    unit=None,
    rent=8000,
    rooms=2,
    more=(),
    right=None,
    runit=None,
    home=None,
):
    """Main, the branch and the law's facts entered, for one family."""

    def build(p0, u0):
        people = {"p0": dict(dict(age=45, housing_benefit_reported=1), **p0)}
        for n, m in enumerate(more):
            people[f"p{n + 1}"] = dict(m)
        u = dict(dict(would_claim_uc=False), **u0)
        w = lambda d: {a: {year: v} for a, v in d.items()}
        return dict(
            people={a: w(v) for a, v in people.items()},
            benunits={"b": dict(members=list(people), **w(u))},
            households={
                "h": dict(
                    members=list(people),
                    **w(
                        dict(
                            dict(
                                local_authority="MAIDSTONE",
                                tenure_type="RENT_FROM_COUNCIL",
                                rent=rent,
                                num_bedrooms=rooms,
                            ),
                            **(home or {}),
                        )
                    ),
                )
            },
        )

    base = build(person, unit or {})
    return base, build(dict(person, **(right or {})), dict(unit or {}, **(runit or {})))


UCU = dict(
    would_claim_uc=True, claims_universal_credit=True, would_claim_housing_benefit=False
)
CASES = {
    "23, work-related ESA, 2024": (
        2024,
        dict(age=23, esa_contrib_reported=4706, esa_includes_support_component=False),
        {},
        8000,
        2,
        (),
        {},
        dict(housing_benefit_has_main_phase_esa=True),
    ),
    "23, work-related ESA, 2026": (
        2026,
        dict(
            age=23, esa_contrib_reported=4968.60, esa_includes_support_component=False
        ),
        {},
        8000,
        2,
        (),
        {},
        dict(housing_benefit_has_main_phase_esa=True),
    ),
    "45, work-related ESA, permitted work 100 a week, 2024": (
        2024,
        dict(
            esa_contrib_reported=4706,
            esa_includes_support_component=False,
            employment_income=5200,
            hours_worked=416,
        ),
        {},
        8000,
        2,
        (),
        {},
        dict(housing_benefit_permitted_work_disregard=5200),
    ),
    "carer, pay 6000, 2024": (
        2024,
        dict(
            carers_allowance_reported=4258.80, employment_income=6000, hours_worked=520
        ),
        {},
        6000,
        2,
        (),
        {},
        dict(housing_benefit_special_earnings_disregard_eligible=True),
    ),
    "couple, credits-only limited capability entered, partner pay 9000, 2016": (
        2016,
        dict(is_claimant_or_partner=True),
        dict(housing_benefit_claimant_has_limited_capability_for_work=True),
        8000,
        2,
        (
            dict(
                age=45,
                is_claimant_or_partner=True,
                employment_income=9000,
                hours_worked=1000,
            ),
        ),
        {},
        {},
    ),
    "UC single, support-group ESA, 2024": (
        2024,
        dict(esa_contrib_reported=7186.40, esa_includes_support_component=True),
        UCU,
        8000,
        2,
        (),
        dict(uc_limited_capability_for_WRA=True),
        {},
    ),
    "UC single, support-group ESA, 2026": (
        2026,
        dict(esa_contrib_reported=7586.80, esa_includes_support_component=True),
        UCU,
        9600,
        2,
        (),
        dict(uc_limited_capability_for_WRA=True),
        {},
    ),
    "UC single, support-group ESA with PIP, 2024": (
        2024,
        dict(
            esa_contrib_reported=7186.40,
            esa_includes_support_component=True,
            pip_m_category="STANDARD",
        ),
        UCU,
        8000,
        2,
        (),
        dict(uc_limited_capability_for_WRA=True),
        {},
    ),
    "UC parent, child middle DLA, 2026": (
        2026,
        dict(age=35),
        UCU,
        9600,
        3,
        (dict(age=8, dla_sc_category="MIDDLE"),),
        {},
        {},
    ),
    "UC parent, child PIP mobility 16, 2024": (
        2024,
        dict(age=40),
        UCU,
        9600,
        3,
        (
            dict(
                age=16,
                pip_m_category="STANDARD",
                is_child_or_qualifying_young_person_for_child_benefit=True,
                is_qualifying_young_person_for_universal_credit=True,
            ),
        ),
        {},
        {},
    ),
    "HB lone parent income 5000": (
        2024,
        dict(age=35),
        dict(housing_benefit_applicable_income=5000),
        8000,
        3,
        (dict(age=8),),
        {},
        {},
    ),
    "HB lone parent income 4706": (
        2024,
        dict(age=35),
        dict(housing_benefit_applicable_income=4706),
        8000,
        3,
        (dict(age=8),),
        {},
        {},
    ),
    "HB lone parent income 4707": (
        2024,
        dict(age=35),
        dict(housing_benefit_applicable_income=4707),
        8000,
        3,
        (dict(age=8),),
        {},
        {},
    ),
    "HB lone parent, foster child only, income 9000": (
        2024,
        dict(age=35),
        dict(housing_benefit_applicable_income=9000),
        8000,
        3,
        (
            dict(
                age=8,
                is_looked_after_child=True,
                is_child_or_young_person_placed_with_family=True,
            ),
        ),
        {},
        {},
    ),
    "UC 62, 9600, 2026": (2026, dict(age=62), UCU, 9600, 2, (), {}, {}),
    "NI UC 62, 14004": (
        2026,
        dict(age=62),
        dict(UCU, uc_unearned_income=14004),
        9600,
        2,
        (),
        {},
        {},
        dict(
            local_authority="BELFAST",
            country="NORTHERN_IRELAND",
            region="NORTHERN_IRELAND",
        ),
    ),
    "protected 12000 at 9600, 2026": (
        2026,
        dict(age=62),
        dict(
            housing_benefit_protected_social_rent=12000,
            housing_benefit_applicable_income=0,
        ),
        9600,
        2,
        (),
        {},
        {},
    ),
}


def test_hand(monkeypatch):
    lines = [
        "@HAND paid main | now | law's facts entered on the branch ; entitlement main/now ; income, applicable amount now"
    ]
    for label, (
        year,
        person,
        unit,
        rent,
        rooms,
        more,
        right,
        runit,
        *home,
    ) in CASES.items():
        if not NEW:
            unit = {
                a: v
                for a, v in unit.items()
                if a != "housing_benefit_protected_social_rent"
            }
        try:
            a, b = hand(
                year,
                person,
                unit,
                rent,
                rooms,
                more,
                right,
                runit,
                home[0] if home else None,
            )
            m, n, r = (
                calc(a, year, monkeypatch, "main"),
                calc(a, year, monkeypatch, ""),
                calc(b, year, monkeypatch, ""),
            )
            tot = lambda x: f"{x[HB][0] + x[UC][0]:.2f}"
            lines.append(
                f"  {label}: {tot(m)} | {tot(n)} | {tot(r)} ; {m[E][0]:.2f}/{n[E][0]:.2f} ; {n[FACTS[2]][0]:.2f}, {n[FACTS[3]][0]:.2f} ; UC elem {n[U][0]:.2f}"
            )
        except Exception as e:
            lines.append(f"  {label}: {type(e).__name__} {str(e)[:160]}")

    # Two single tenants in one simulation, the council's applicable amount entered for the first only.
    def two(entered):
        s = {"people": {}, "benunits": {}, "households": {}}
        for x in "ab":
            s["people"][x] = dict(
                age={2024: 45},
                employment_income={2024: 10000},
                hours_worked={2024: 900},
                housing_benefit_reported={2024: 1},
            )
            s["benunits"][x] = dict(members=[x], would_claim_uc={2024: False})
            s["households"][x] = dict(
                members=[x],
                local_authority={2024: "MAIDSTONE"},
                tenure_type={2024: "RENT_FROM_COUNCIL"},
                rent={2024: 8000},
                num_bedrooms={2024: 2},
            )
        if entered:
            s["benunits"]["a"]["housing_benefit_applicable_amount"] = {2024: 4706}
        return s

    for entered in (False, True):
        s = two(entered)
        m, n = calc(s, 2024, monkeypatch, "main"), calc(s, 2024, monkeypatch, "")
        lines.append(
            f"  two homes, amount entered for the first {entered}: main {m[HB].round(2)} now {n[HB].round(2)} aa {n[FACTS[3]]}"
        )
    pytest.fail("\n".join(lines), pytrace=False)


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
