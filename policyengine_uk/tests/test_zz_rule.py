"""Throwaway: a scalar reading of Schedule II over drawn homes."""
import numpy as np
import pytest
from policyengine_uk import Simulation

RATES = {
    2016: (14.65, [(133, 33.65), (195, 46.20), (253, 75.60), (338, 86.10), (420, 94.50)]),
    2019: (15.60, [(143, 35.85), (209, 49.20), (272, 80.55), (363, 91.70), (451, 100.65)]),
    2023: (18.10, [(162, 41.60), (236, 57.10), (308, 93.40), (410, 106.35), (511, 116.75)]),
    2026: (20.40, [(192, 46.85), (279, 64.35), (365, 105.20), (485, 119.85), (605, 131.45)]),
}
PC = "pension_credit_non_dependant_exception"
OUT = {"ADDITIONAL_SPOUSE", "CHARITY_CARER", "CO_OWNER", "LODGER_HOUSEHOLD"}


def draw(rng, year):
    def pick(*options, p=None):
        return options[rng.choice(len(options), p=p)]

    homes = []
    for h in range(500):
        fams = []
        n_cost = pick(1, 2, p=[0.65, 0.35])
        for f in range(n_cost + pick(0, 1, 2, 3)):
            costs = f < n_cost
            fam = dict(
                costs=float(pick(15, 60.5, 75, 150, 300)) if costs else 0.0,
                sharer=bool(rng.random() < 0.15),
                lives=pick("EVERY_JOINT_OCCUPIER", "HOUSEHOLD_HEAD_FAMILY", "OTHER_JOINT_OCCUPIERS", p=[0.8, 0.1, 0.1]),
                relation=pick("UNKNOWN", "CLOSE_RELATIVE", "NOT_CLOSE_RELATIVE", p=[0.5, 0.25, 0.25]),
                agreement=pick("UNKNOWN", "COMMERCIAL", "NON_COMMERCIAL", p=[0.5, 0.25, 0.25]),
                people=[],
            )

            def person(age, couple):
                hours = float(pick(0, 15, 16, 35)) if age < 68 else 0.0
                p = dict(
                    age=age,
                    couple=couple,
                    hours=hours,
                    pay=float(pick(80, 150, 191.99, 192, 260, 365, 500, 700)) if hours else 0.0,
                    pension=float(pick(0, 90, 300)) if age >= 68 else 0.0,
                    pays=False,
                    exception="NONE" if costs and couple or rng.random() < 0.75 else pick(*sorted(OUT), "HOME_ELSEWHERE", "YOUTH_TRAINING_ALLOWANCE"),
                    education=pick("NOT_IN_EDUCATION", "TERTIARY", p=[0.85, 0.15]),
                    he=bool(rng.random() < 0.05),
                    ft=bool(rng.random() < 0.05),
                    blind=bool(rng.random() < 0.08),
                    leave=float(pick(0, 120, p=[0.85, 0.15])),
                    isupp=0.0, jsa=0.0, esa=0.0, uc=0.0, pc=0.0, support=bool(rng.random() < 0.5),
                    hb=0.0,
                )
                if age < 68:
                    which = pick("", "isupp", "jsa", "esa", "uc", p=[0.6, 0.1, 0.1, 0.1, 0.1])
                    if which:
                        p[which] = 90.0
                elif not costs and rng.random() < 0.2:
                    p["pc"] = 40.0
                return p

            old = costs or rng.random() < 0.2
            base = int(rng.integers(72, 90)) if old else int(rng.integers(20, 60))
            fam["people"].append(person(base, True))
            if rng.random() < 0.4:
                fam["people"].append(person(max(20, base - int(rng.integers(0, 4))), True))
            if (old or base > 45) and rng.random() < 0.4:
                fam["people"].append(person(int(pick(18, 19, 20, 24, 25, 26)), False))
            if not costs and rng.random() < 0.3:
                for p in fam["people"][: pick(1, 2)]:
                    p["pays"] = p["couple"]
            if costs and rng.random() < 0.1:
                fam["people"][0]["hb"] = 30.0
            fams.append(fam)
        head = int(rng.integers(len(fams)))
        for f, fam in enumerate(fams):
            fam["head"] = f == head
            for i, p in enumerate(fam["people"]):
                p["head"] = f == head and i == 0
                if fam["head"]:
                    p["pays"] = False
        homes.append(dict(fams=fams, rent=float(pick(0, 100, p=[0.7, 0.3])), region=pick("LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND")))
    return homes


def expected(home, year):
    lowest, bands = RATES[year]
    fams = home["fams"]
    tenant = [f["head"] or f["sharer"] for f in fams]
    hosts_all = [f["costs"] > 0 for f in fams]
    other_costs = any(c and not f["head"] for f, c in zip(fams, hosts_all))
    due = [0.0] * len(fams)

    def flagged(fam, p, kinds):
        return p["exception"] in kinds or (p["couple"] and any(q["couple"] and q["exception"] in kinds for q in fam["people"]))

    def lodger(fam, p):
        return p["pays"] and fam["agreement"] != "NON_COMMERCIAL" and fam["relation"] != "CLOSE_RELATIVE"

    def lives(c, g):
        fam, host = fams[g], fams[c]
        if fam["costs"] > 0 or fam["lives"] == "EVERY_JOINT_OCCUPIER" or not other_costs:
            return True
        return host["head"] == (fam["lives"] == "HOUSEHOLD_HEAD_FAMILY")

    def non_dep(c, g, p):
        fam = fams[g]
        out = flagged(fam, p, {"ADDITIONAL_SPOUSE", "CHARITY_CARER", "CO_OWNER"}) or lodger(fam, p)
        out = out or (flagged(fam, p, {"LODGER_HOUSEHOLD"}) and fam["relation"] != "CLOSE_RELATIVE")
        if out:
            return False
        if g == c:
            return not p["couple"] and p["age"] >= 20
        if fam["costs"] > 0 and p["couple"]:
            return False
        holder = fam["costs"] > 0 or tenant[g] or any(q["couple"] and flagged(fam, q, {"CO_OWNER"}) for q in fam["people"])
        if any(lodger(fam, q) for q in fam["people"]) and not holder and fam["relation"] != "CLOSE_RELATIVE":
            return False
        if p["couple"] and tenant[c] and tenant[g]:
            return False
        if fam["head"] and home["rent"] and not fam["costs"] and not tenant[c]:
            return False
        return lives(c, g)

    def own_amount(fam, g, p):
        def gross(q):
            return q["pay"] + q["pension"] + q["leave"] + q["isupp"] + q["jsa"] + q["esa"] + q["uc"] + q["pc"]

        young = p["age"] < 25
        student = (p["education"] != "NOT_IN_EDUCATION" or p["he"] or p["ft"]) and p["age"] < 67
        if p["age"] < 18 or p["exception"] in ("HOME_ELSEWHERE", "YOUTH_TRAINING_ALLOWANCE") or student or p["pc"]:
            return 0
        if young and (p["isupp"] or p["jsa"]):
            return 0
        if young and p["esa"] and (year > 2016 or not p["support"]):
            return 0
        if young and p["uc"] and not p["pay"] and not p["leave"]:
            return 0
        # 14(7)(dd): a reported award of a family with costs or the tenancy
        for c, host in enumerate(fams):
            if any(q["couple"] and q["hb"] for q in host["people"]) and lives(c, g) and not (c == g and p["couple"]):
                return 0
        if p["hours"] < 16 or p["isupp"] or p["jsa"] or p["leave"]:
            return lowest
        income = sum(gross(q) for q in fam["people"] if q["couple"]) if p["couple"] else gross(p)
        amount = lowest
        for edge, value in bands:
            if income >= edge - 1e-9:
                amount = value
        return amount

    for g, fam in enumerate(fams):
        units = [[p for p in fam["people"] if p["couple"]]] + [[p] for p in fam["people"] if not p["couple"]]
        for unit in units:
            amount = max(own_amount(fam, g, p) for p in unit)
            sharing = [c for c in range(len(fams)) if hosts_all[c] and non_dep(c, g, unit[0])]
            total = sum(fams[c]["costs"] for c in sharing)
            for c in sharing:
                due[c] += amount if len(sharing) == 1 else np.floor(100 * amount * fams[c]["costs"] / total + 0.5 + 1e-7) / 100
    result = []
    for c, fam in enumerate(fams):
        blind = any(p["couple"] and p["blind"] for p in fam["people"])
        result.append(0 if blind else min(fam["costs"], due[c]))
    return result


KEYS = dict(
    age="age", couple="is_claimant_or_partner", hours="weekly_hours", pays="pays_rent_to_householder",
    exception=PC, education="current_education", he="in_HE", ft="is_in_full_time_education", blind="is_blind",
    support="esa_includes_support_component", head="is_household_head",
)
WEEKLY = dict(
    pay="employment_income", pension="state_pension", leave="statutory_sick_pay", isupp="income_support_reported",
    jsa="jsa_income_reported", esa="esa_income_reported", uc="universal_credit_reported", pc="pension_credit_reported",
    hb="housing_benefit_reported",
)


@pytest.mark.parametrize("year,seed", [(y, s) for y in RATES for s in (1, 2)])
def test_rule(year, seed):
    homes = draw(np.random.default_rng(100 * year + seed), year)
    people, units, houses, wanted, where = {}, {}, {}, [], []
    for h, home in enumerate(homes):
        names = []
        for f, fam in enumerate(home["fams"]):
            mine = []
            for i, p in enumerate(fam["people"]):
                name = f"p{h}_{f}_{i}"
                mine.append(name)
                people[name] = {
                    **{KEYS[k]: {year: p[k]} for k in KEYS},
                    **{WEEKLY[k]: {year: p[k] * 52} for k in WEEKLY},
                    "householder_relationship": {year: fam["relation"]},
                    "householder_rent_agreement_type": {year: fam["agreement"]},
                }
            units[f"f{h}_{f}"] = {
                "members": mine,
                "pension_credit_eligible_housing_costs": {year: fam["costs"] * 52},
                "liable_for_share_of_household_rent": {year: fam["sharer"]},
                "non_dependant_normally_resides_with": {year: fam["lives"]},
                "claims_universal_credit": {year: False},
                "claims_all_entitled_benefits": {year: False},
                "would_claim_housing_benefit": {year: False},
                "would_claim_pc": {year: fam["costs"] > 0},
            }
            names += mine
        houses[f"h{h}"] = {
            "members": names, "rent": {year: home["rent"] * 52}, "region": {year: home["region"]},
            "tenure_type": {year: "RENT_FROM_HA" if home["rent"] else "OWNED_OUTRIGHT"},
        }
        wanted += expected(home, year)
        where += [(h, f) for f in range(len(home["fams"]))]
    sim = Simulation(situation=dict(people=people, benunits=units, households=houses))
    costs = sim.calculate("pension_credit_eligible_housing_costs", year)
    got = (np.asarray(costs, float) - np.asarray(sim.calculate("housing_costs_minimum_guarantee_addition", year), float)) / 52
    wanted = np.array(wanted)
    bad = np.flatnonzero(np.abs(got - wanted) > 0.006)
    claim = costs > 0
    lines = [f"RULE {year} {seed}: homes {len(homes)} claims {claim.sum()} with deduction {(got > 0).sum()} wrong {len(bad)} in {len({where[b][0] for b in bad})} homes"]
    for h in sorted({where[b][0] for b in bad})[:3]:
        rows = [i for i, w in enumerate(where) if w[0] == h]
        short = [
            {k: v for k, v in fam.items() if k != "people"} | {"people": [{k: v for k, v in p.items() if v not in (False, 0.0, "NONE", "NOT_IN_EDUCATION")} for p in fam["people"]]}
            for fam in homes[h]["fams"]
        ]
        lines.append(f"home {h} rent {homes[h]['rent']} got {got[rows].round(2)} want {wanted[rows].round(2)} {short}")
    raise AssertionError("\n".join(lines))
