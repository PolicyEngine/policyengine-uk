"""Throwaway comparison, not for merging."""
import hashlib, random
import numpy as np, pytest
from policyengine_uk import Simulation, CountryTaxBenefitSystem

NEW = "housing_benefit_unused_bedrooms" in CountryTaxBenefitSystem().variables
PLACES = [("SOUTH_EAST", "MAIDSTONE"), ("WALES", "CARDIFF"), ("SCOTLAND", "LOTHIAN"), ("NORTHERN_IRELAND", "BELFAST")]
OUT = ["housing_benefit", "housing_benefit_LHA_rate", "housing_benefit_LHA_allowed_bedrooms", "housing_benefit_LHA_additional_bedrooms", "housing_benefit_LHA_cannot_share_bedrooms", "is_housing_benefit_young_individual", "is_housing_benefit_qualifying_parent_or_carer", "universal_credit", "LHA_allowed_bedrooms", "pension_credit", "council_tax_benefit", "best_start_grant", "best_start_foods", "benefit_cap_reduction", "child_benefit", "income_support", "housing_benefit_entitlement"]
HOME = ["household_net_income", "household_tax", "household_benefits"]


def rooms_for(children):
    """Brute force: fewest rooms, two to a room."""
    if not children:
        return 0
    (a, m), rest = children[0], children[1:]
    best = 1 + rooms_for(rest)
    for j, (b, n) in enumerate(rest):
        if m == n or (a < 10 and b < 10):
            best = min(best, 1 + rooms_for(rest[:j] + rest[j + 1 :]))
    return best


def draw(rng, n, year):
    people, units, homes, facts = {}, {}, {}, []
    for h in range(n):
        region, brma = PLACES[h % 4]
        fams = [None] + rng.choice([[], [], ["non_dependant"], ["sharer"], ["lodger"]])
        members, hf = [], []
        for f, role in enumerate(fams):
            ids, u = [], f"h{h}f{f}"
            pens = rng.random() < 0.2
            couple = rng.random() < 0.4
            between = rng.random() < 0.35
            info = dict(role=role or "head", adults=[], kids=[], between=between, couple=couple, region=region, year=year)
            for a in range(2 if couple else 1):
                p = f"{u}a{a}"
                age = rng.randint(67, 88) if pens else rng.choice([22, 28, 34, 35, 40, 52, 60])
                emp = 0 if pens else rng.choice([0, 0, 0, 6_000, 14_500, 21_000])
                care = rng.random() < 0.1
                people[p] = dict(age=age, is_male=rng.random() < 0.5, is_household_head=f == 0 and a == 0,
                    is_claimant_or_partner=True, employment_income=emp,
                    self_employment_income=rng.choice([0, 0, 0, 0, -3_000, 4_000]),
                    state_pension_reported=8_000 if pens else 0, private_pension_income=rng.choice([0, 3_000]) if pens else 0,
                    savings_interest_income=rng.choice([0, 0, 50]),
                    housing_benefit_reported=rng.choice([0, 1, 1, 1]) if a == 0 else 0,
                    is_housing_benefit_approved_foster_parent_without_placement=between and a == 0,
                    is_approved_foster_parent_without_placement=between and a == 0,
                    is_looked_after_by_local_authority=False, is_placed_for_adoption=False,
                    dla_sc_middle_plus=care, has_non_resident_overnight_carer=care,
                    cannot_reasonably_share_bedroom_due_to_disability=False, current_education="NOT_IN_EDUCATION",
                    rent_paid_as_lodger=5_000 if role == "lodger" and a == 0 else 0)
                info["adults"].append((age, care)); ids.append(p)
            for c in range(rng.choice([0, 0, 1, 1, 2, 3])):
                p = f"{u}c{c}"
                age = rng.choice([1, 5, 8, 9, 10, 12, 15, 16, 17])
                kind = rng.choice(["own", "own", "foster", "adopt"])
                care = rng.random() < 0.15
                cant = rng.random() < 0.1
                male = rng.random() < 0.5
                people[p] = dict(age=age, is_male=male, is_household_head=False, is_claimant_or_partner=False,
                    employment_income=0, self_employment_income=0, state_pension_reported=0, private_pension_income=0, savings_interest_income=0,
                    housing_benefit_reported=0, is_housing_benefit_approved_foster_parent_without_placement=False,
                    is_approved_foster_parent_without_placement=False,
                    is_looked_after_by_local_authority=kind == "foster", is_placed_for_adoption=kind == "adopt",
                    dla_sc_middle_plus=care or cant, has_non_resident_overnight_carer=care,
                    cannot_reasonably_share_bedroom_due_to_disability=cant,
                    current_education="UPPER_SECONDARY" if age >= 16 else "LOWER_SECONDARY", rent_paid_as_lodger=0)
                info["kids"].append((age, male, kind, care)); ids.append(p)
            units[u] = dict(members=ids, claims_universal_credit=rng.random() < 0.25,
                liable_for_share_of_household_rent=role == "sharer", would_claim_housing_benefit=True)
            members += ids; hf.append(info)
        beds = rng.choice([0, 1, 1, 2, 2, 3, 3, 4, 5])
        homes[f"h{h}"] = dict(members=members, rent=rng.choice([4_000, 9_000, 21_000]), tenure_type=rng.choice(["RENT_PRIVATELY"] * 5 + ["RENT_FROM_COUNCIL"]),
            region=region, brma=brma, num_bedrooms=beds, is_shared_accommodation=False)
        for i, me in enumerate(hf):
            # oracle: everyone in the home, less children placed with this family
            used, kids = 0, []
            for j, x in enumerate(hf):
                used += 1
                for (age, male, kind, care) in x["kids"]:
                    if i == j and kind != "own":
                        continue
                    if age >= 16: used += 1
                    else: kids.append((age, male))
            used += rooms_for(kids)
            route = me["between"] or any(k[2] != "own" for k in me["kids"])
            me.update(beds=beds, used=used, route=route, ok=route and (beds == 0 or beds > used), home=h, two=len(hf) > 1)
            facts.append(me)
    return dict(people=people, benunits=units, households=homes), facts


def run(situation, year, unused=None, reform=None):
    if unused is not None:
        situation = dict(situation, households={k: dict(v, housing_benefit_unused_bedrooms=unused) for k, v in situation["households"].items()})
    sim = Simulation(situation=situation, reform=reform)
    r = {}
    for v in OUT:
        ent = sim.tax_benefit_system.variables[v].entity.key
        r[v] = np.asarray(sim.calculate(v, year, map_to="benunit") if ent == "person" else sim.calculate(v, year)).astype(float)
    for v in HOME:
        r[v] = np.asarray(sim.calculate(v, year)).astype(float)
    return r


def digest(r):
    return hashlib.sha256(b"".join(np.round(r[k], 2).tobytes() + b"|" for k in sorted(r))).hexdigest()[:10]


@pytest.mark.parametrize("years", [(2015, 2016, 2017), (2018, 2020, 2021), (2023, 2024, 2025), (2026, 2027, 2030)])
def test_table(years):
    lines = []
    for y in years:
        sit, facts = draw(random.Random(9000 + y), 240, y)
        reform = {"gov.dwp.LHA.shared_accommodation_age_threshold": {f"{y}-01-01.{y+1}-12-31": 25}} if y in (2017, 2030) else None
        if not NEW:
            r = run(sit, y, reform=reform)
            lines.append(f"{y} MAIN digest {digest(r)} hb {r['housing_benefit'].sum():.2f}")
            continue
        old, new = run(sit, y, 1, reform), run(sit, y, None, reform)
        route = np.array([x["route"] for x in facts]); ok = np.array([x["ok"] for x in facts])
        q = new["is_housing_benefit_qualifying_parent_or_carer"].astype(bool)
        d = {k: new[k] - old[k] for k in new}
        hb = d["housing_benefit"]; ch = np.abs(hb) > 0.005
        other = {k: int((np.abs(d[k]) > 0.005).sum()) for k in OUT if k not in ("housing_benefit",) and (np.abs(d[k]) > 0.005).any()}
        home = np.array([x["home"] for x in facts])
        nd = np.bincount(home, hb + d["best_start_grant"] + d["best_start_foods"], minlength=240)
        resid = np.abs(d["household_net_income"] - nd) > 0.02
        lines.append(f"{y} old-digest {digest(old)} hb {old['housing_benefit'].sum():.2f} | flag wrong {int((q != ok).sum())} of {int(route.sum())} routes | HB down {int((hb < -.005).sum())} up {int((hb > .005).sum())} max {hb.min():.2f} | changed with ok flag {int((ch & ok).sum())} | home income unexplained {int(resid.sum())} | {other}")
        for i in np.where(resid)[0][:3]:
            lines.append(f"   resid home {i}: net {d['household_net_income'][i]:.2f} tax {d['household_tax'][i]:.2f} ben {d['household_benefits'][i]:.2f} hb etc {nd[i]:.2f}")
        for i in np.where(q != ok)[0][:2]:
            lines.append(f"   flag {facts[i]}")
        for i in np.where(hb > 0.005)[0][:2]:
            lines.append(f"   up {hb[i]:.2f} {facts[i]}")
    pytest.fail("\n".join(lines), pytrace=False)
