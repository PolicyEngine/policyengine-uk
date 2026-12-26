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


def keyed(situation, year):
    out = {}
    for group, items in situation.items():
        out[group] = {n: {k: v if k == "members" or isinstance(v, dict) else {year: v} for k, v in d.items()} for n, d in items.items()}
    return out


def run(situation, year, unused=None, reform=None):
    if unused is not None:
        situation = dict(situation, households={k: dict(v, housing_benefit_unused_bedrooms=unused) for k, v in situation["households"].items()})
    sim = Simulation(situation=keyed(situation, year), reform=reform)
    r = {}
    for v in OUT:
        ent = sim.tax_benefit_system.variables[v].entity.key
        r[v] = np.asarray(sim.calculate(v, year, map_to="benunit") if ent == "person" else sim.calculate(v, year)).astype(float)
    for v in HOME:
        r[v] = np.asarray(sim.calculate(v, year)).astype(float)
    return r


def digest(r):
    return hashlib.sha256(b"".join(np.round(r[k], 2).tobytes() + b"|" for k in sorted(r))).hexdigest()[:10]


@pytest.mark.skip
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
        kinds = {}
        for i in np.where(hb < -0.005)[0]:
            x = facts[i]
            k = (x["region"][:5], "placed" if any(c[2] != "own" for c in x["kids"]) else "between", "couple" if x["couple"] else "single", "pens" if x["adults"][0][0] >= 66 else "u35" if x["adults"][0][0] < 35 else "35+", x["role"])
            kinds[k] = min(kinds.get(k, 0), round(hb[i]))
        lines.append("   losers: " + "; ".join(f"{'/'.join(k)} {v}" for k, v in sorted(kinds.items(), key=lambda z: z[1])[:9]) + f" ({len(kinds)} kinds) ended {int(((new['housing_benefit'] < .005) & (hb < -.005)).sum())}")
        for i in np.where(resid)[0][:3]:
            lines.append(f"   resid home {i}: net {d['household_net_income'][i]:.2f} tax {d['household_tax'][i]:.2f} ben {d['household_benefits'][i]:.2f} hb etc {nd[i]:.2f}")
        for i in np.where(q != ok)[0][:2]:
            lines.append(f"   flag {facts[i]}")
        for i in np.where(hb > 0.005)[0][:2]:
            lines.append(f"   up {hb[i]:.2f} {facts[i]}")
    pytest.fail("\n".join(lines), pytrace=False)


def one(year, people, units, home, more=None):
    sit = dict(people=people, benunits=units, households={"home": dict(tenure_type="RENT_PRIVATELY", region="SOUTH_EAST", brma="MAIDSTONE", rent=21_000, members=list(people), **home)})
    for k, v in (more or {}).items():
        sit[k] = {**sit[k], **v}
    return keyed(sit, year)


def test_named():
    F = "is_housing_benefit_approved_foster_parent_without_placement"
    R = "housing_benefit_reported"
    U = "housing_benefit_unused_bedrooms"
    nouc = dict(claims_universal_credit=False)
    names = ["housing_benefit", "housing_benefit_LHA_category", "housing_benefit_LHA_allowed_bedrooms", "is_housing_benefit_qualifying_parent_or_carer", "is_housing_benefit_young_individual"]
    lines = []

    def show(label, sit, **kw):
        if not NEW:
            for part in [sit[g] for g in ('people', 'benunits', 'households')]:
                for d in part.values():
                    for k in (U, "has_other_housing_benefit_shared_rate_exemption"):
                        d.pop(k, None)
        sim = Simulation(situation=sit, **kw)
        y = 2024
        res = []
        for v in names:
            a = sim.calculate(v, y)
            a = a.decode_to_str() if hasattr(a, "decode_to_str") else np.asarray(a)
            res.append([x if isinstance(x, str) else round(float(x), 2) for x in a])
        lines.append(f"{label}: {res}")

    c = {"age": 40, "is_household_head": True, F: True, R: 1, "is_claimant_or_partner": True}
    show("1 one bed between placements", one(2024, {"a": c}, {"u": dict(members=["a"], **nouc)}, dict(num_bedrooms=1)))
    # another home enters the count, this one does not
    two = one(2024, {"a": c}, {"u": dict(members=["a"], **nouc)}, dict(num_bedrooms=2))
    two["people"]["b"] = {k: {2024: v} for k, v in c.items()}
    two["benunits"]["w"] = {"members": ["b"], "claims_universal_credit": {2024: False}}
    two["households"]["next"] = {**two["households"]["home"], "members": ["b"], U: {2024: 0}}
    show("2 home without count beside a home that enters 0", two)
    show("3 council tenant one bed", one(2024, {"a": c}, {"u": dict(members=["a"], **nouc)}, dict(num_bedrooms=1) ) | {})
    care = {**c, "age": 22, F: False}
    show("4 care leaver 22 exempt, self-contained", one(2024, {"a": care}, {"u": dict(members=["a"], has_other_housing_benefit_shared_rate_exemption=True, **nouc)}, dict(num_bedrooms=1)))
    show("5 care leaver 22 exempt, shared home", one(2024, {"a": care}, {"u": dict(members=["a"], has_other_housing_benefit_shared_rate_exemption=True, **nouc)}, dict(num_bedrooms=1, is_shared_accommodation=True)))
    kid = {"age": 5, "is_claimant_or_partner": False, "is_looked_after_by_local_authority": True, "is_household_head": False}
    own = {"age": 7, "is_claimant_or_partner": False, "is_household_head": False}
    d = {**c, F: False}
    for beds in (1, 2, 3):
        show(f"6 parent, own child 7, foster child 5, {beds} beds", one(2024, {"a": d, "o": own, "k": kid}, {"u": dict(members=["a", "o", "k"], **nouc)}, dict(num_bedrooms=beds)))
    y17 = {**kid, "age": 17, "current_education": "UPPER_SECONDARY"}
    n17 = {**kid, "age": 17, "current_education": "NOT_IN_EDUCATION"}
    show("7 foster 17 at school, 2 beds", one(2024, {"a": d, "k": y17}, {"u": dict(members=["a", "k"], **nouc)}, dict(num_bedrooms=2)))
    show("8 foster 17 not at school, 2 beds", one(2024, {"a": d, "k": n17}, {"u": dict(members=["a", "k"], **nouc)}, dict(num_bedrooms=2)))
    p1 = {**c, "pip_dl": 5_000, "cannot_reasonably_share_bedroom_due_to_disability": True}
    p2 = {"age": 41, "is_claimant_or_partner": True, "is_household_head": False}
    for beds in (1, 2, 3):
        show(f"9 couple who cannot share, between placements, {beds} beds", one(2024, {"a": p1, "b": p2}, {"u": dict(members=["a", "b"], **nouc)}, dict(num_bedrooms=beds)))
    pens = {**c, "age": 70, "state_pension_reported": 8_000}
    show("10 pensioner one bed", one(2024, {"a": pens}, {"u": dict(members=["a"], **nouc)}, dict(num_bedrooms=1)))
    dau = {**c, "age": 32, "is_household_head": False, F: False}
    for un in (None, 0, 1):
        h = dict(num_bedrooms=3) | ({} if un is None else {U: un})
        show(f"11 parent 60 between placements, daughter with foster child, 3 beds, unused {un}", one(2024, {"a": {**c, "age": 60}, "b": dau, "k": kid}, {"u": dict(members=["a"], **nouc), "w": dict(members=["b", "k"], **nouc)}, h))
    ax = one(2024, {"a": {**c}}, {"u": dict(members=["a"], **nouc)}, dict(num_bedrooms=1, **{U: 1}))
    ax["axes"] = [[dict(name="employment_income", min=0, max=12_000, count=3, period=2024)]]
    show("12 axis on pay, one bed, unused 1", ax)
    base = one(2024, {"a": c}, {"u": dict(members=["a"], **nouc)}, dict(num_bedrooms=1))
    show("13 fosters nobody", one(2024, {"a": d}, {"u": dict(members=["a"], **nouc)}, dict(num_bedrooms=1)))
    show("14 status entered directly, one bed", one(2024, {"a": d}, {"u": dict(members=["a"], is_housing_benefit_qualifying_parent_or_carer=True, **nouc)}, dict(num_bedrooms=1)))
    pytest.fail("\n".join(lines), pytrace=False)
