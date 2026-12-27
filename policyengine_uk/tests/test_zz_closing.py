"""Throwaway comparison of drawn homes. Not for merging."""

import hashlib
import os
from random import Random

import numpy as np
import pytest

YEARS = list(range(2015, 2031))
N = 170
SPP = {2013: 34.80, 2014: 35.75, 2015: 36.20, 2016: 36.20, 2017: 36.55, 2018: 37.65, 2019: 38.55, 2020: 39.20, 2021: 39.40, 2022: 40.60, 2023: 44.70, 2024: 47.70, 2025: 48.50, 2026: 50.35}
BASE = {2020: 74.35, 2021: 74.70, 2022: 77.00, 2023: 84.80, 2024: 90.50, 2025: 92.05}
KID = {2013: 65.62, 2014: 66.33, 2015: 66.90, 2016: 66.90, 2017: 66.90, 2018: 66.90, 2019: 66.90, 2020: 68.27, 2021: 68.60, 2022: 70.80, 2023: 77.78, 2024: 83.24, 2025: 84.66, 2026: 87.88}


def pairs(children):
    """Fewest rooms for children who may share, by trying every pairing."""
    if not children:
        return 0
    (age, male), *rest = children
    best = pairs(rest)
    for i, (a, m) in enumerate(rest):
        if m == male or max(a, age) < 10:
            best = min(best, pairs(rest[:i] + rest[i + 1:]))
    return 1 + best


def draw(year, n=N):
    q = Random(91_000 + year)
    r = Random(83_500 + year)
    homes = []
    for i in range(2 * n if year in (2015, 2016) else n):
        nation = r.choice(["ENGLAND", "ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"])
        fams = []
        kind = r.choice(["sole", "sole", "sole", "joint", "joint", "nondep", "lodger", "joint+nondep"])
        roles = {"sole": ["head"], "joint": ["head", "joint"], "nondep": ["head", "nondep"], "lodger": ["head", "lodger"], "joint+nondep": ["head", "joint", "nondep"]}[kind]
        caring = r.random() < 0.6
        for role in roles:
            tenant = role in ("head", "joint")
            couple = r.random() < (0.4 if tenant else 0.15)
            group = r.choice(["work"] * 5 + ["pension", "mixed"]) if tenant else "work"
            a = r.randint(22, 60) if group != "pension" else r.randint(69, 85)
            ps = [dict(age=a, cp=True)]
            if couple:
                b = min(61, max(19, a + r.randint(-6, 6)))
                ps.append(dict(age={"work": b, "pension": r.randint(69, 85), "mixed": 70}[group], cp=True))
            top = max(p["age"] for p in ps)
            if tenant and r.random() < 0.5:
                for _ in range(r.choice([1, 1, 2, 2, 3, 4])):
                    ps.append(dict(age=r.randint(0, 15), cp=False, child=True, placed=r.random() < 0.08, own=r.random() < 0.1))
            if tenant and r.random() < 0.12:
                ps.append(dict(age=r.randint(16, 18), cp=False, qyp=True, placed=r.random() < 0.15))
            if tenant and top >= 44 and r.random() < 0.45:
                for _ in range(r.choice([1, 1, 2])):
                    ps.append(dict(age=r.randint(21, 23), cp=False, grown=True, liable=r.random() < 0.6))
            for p in ps:
                p.setdefault("liable", tenant and p["cp"])
                p["care"] = caring and r.random() < (0.3 if year >= 2017 else 0.5) and not p.get("child") or (caring and p.get("child", False) and r.random() < 0.1)
                p["male"] = r.random() < 0.5
                p["pay"] = p["se"] = p["esa"] = p["hours"] = p["pension"] = 0
            pay = r.choice([0, 0, 0, r.randint(5, 45) * 500, r.randint(5, 45) * 500])
            if group == "work" and pay:
                ps[0]["pay"], ps[0]["hours"] = pay, r.choice([10, 16, 24, 30, 37])
            if group == "work" and not pay and r.random() < 0.3 and ps[0]["age"] >= 25:
                for p in ps[: 2 if couple and r.random() < 0.3 else 1]:
                    p["esa"] = r.choice(["support", "support", "wrag"])
                ps[0]["pension"] = r.choice([0, 0, 1500, 4000])
            if group == "work" and not pay and not ps[0]["esa"] and r.random() < 0.08:
                ps[0]["se"] = -r.randint(1, 60) * 100
            for p in ps:
                p["pip"] = q.choice(["pip", "pip", "dla", "pipdl", "blind"]) if p["cp"] and tenant and group == "work" and q.random() < 0.18 else ""
                p["ind"] = bool(p["pip"]) and q.random() < 0.4
            credits = q.random() < 0.6 and year <= 2024 and any(p.get("child") for p in ps)
            if couple and year >= 2017 and r.random() < 0.1:
                ps[r.choice([0, 1])]["apart"] = True
            fams.append(dict(credits=credits, role=role, ps=ps, couple=couple, group=group,
                             shared=r.random() < 0.03, sanct=r.random() < 0.04, prot=r.random() < 0.05))
        uc = r.random() < 0.5
        tenure = r.choice(["RENT_FROM_COUNCIL"] * 4 + ["RENT_FROM_HA"] * 4 + ["RENT_PRIVATELY", "OWNED_OUTRIGHT"])
        rent = r.choice([r.randint(30, 160) * 100, r.randint(30, 160) * 100, r.randint(60, 180) * 52, r.randint(60, 180) * 52, r.choice([0, -100, 26, 30, 30000])])
        h = dict(nation=nation, fams=fams, uc=uc, tenure=tenure, rent=rent, kind=kind)
        base = hb_rooms(h, 0, year)
        h["rooms"] = max(0, r.choice([0, base - 1, base, base, base + 1, base + 1, base + 2, base + 3]))
        homes.append(h)
    return homes


def hb_rooms(h, k, year):
    """Regulation B13(5) to (9) for the claim of family k, as it stood on 30 April of the year."""
    rooms, sharing = 0, []
    for f, fam in enumerate(h["fams"]):
        couple = [p for p in fam["ps"] if p["cp"]]
        if len(couple) == 2:
            rooms += 2 if any(p.get("apart") for p in couple) else 1
        else:
            rooms += 1
        for p in fam["ps"]:
            if p["cp"] or (p.get("placed") and f == k):
                continue
            if p["age"] >= 16 or p.get("own"):
                rooms += 1
            else:
                sharing.append((p["age"], p["male"]))
    rooms += pairs(sharing)
    # Care: each "unit" is a claimant and partner, or one other liable adult.
    mine, other, rest = [], [], []
    for f, fam in enumerate(h["fams"]):
        cp = [p for p in fam["ps"] if p["cp"]]
        tenant = fam["role"] in ("head", "joint")
        if f == k:
            mine.append(cp)
        elif tenant:
            other.append(cp)
        else:
            rest.append(cp)
        for p in fam["ps"]:
            if not p["cp"]:
                (other if p["liable"] else rest).append([p])
    need = lambda units: sum(any(p["care"] for p in u) for u in units)
    if year >= 2017:
        rooms += (need(mine) + need(rest) > 0) + (need(other) > 0)
    else:
        rooms += need(mine) + need(other)
    # Qualifying parent or carer: one for each tenant couple or single tenant.
    rooms += sum(any(p.get("placed") for p in fam["ps"]) for fam in h["fams"] if fam["role"] in ("head", "joint"))
    return rooms


def uc_rooms(h, k, year):
    """Schedule 4 paragraphs 8 to 12, for a sole renter family."""
    fam = h["fams"][k]
    cp = [p for p in fam["ps"] if p["cp"]]
    rooms = 2 if any(p.get("apart") for p in cp) and len(cp) == 2 else 1
    sharing, unit, foster = [], [], []
    for f, other in enumerate(h["fams"]):
        if other["role"] == "lodger":
            continue
        for p in other["ps"]:
            if f == k and p["cp"]:
                continue
            if p.get("placed"):
                foster.append(p)
                continue
            unit.append(p)
            if p["age"] >= 16 or p.get("own"):
                rooms += 1
            else:
                sharing.append((p["age"], p["male"]))
    rooms += pairs(sharing)
    care = any(p["care"] for p in cp)
    if year >= 2017:
        care = care or any(p["care"] for p in unit + foster)
    return rooms + care + bool(foster)


def cut(rooms, allowed):
    spare = rooms - allowed
    return 1 if rooms <= 0 or spare <= 0 else 0.86 if spare == 1 else 0.75


def esa(p, year):
    extra = {"support": SPP.get(year, 50.35), "wrag": 29.05 if year <= 2017 else 0}
    return round(52 * (BASE.get(year, 73.10 if year < 2020 else 95.55) + extra[p["esa"]]), 2) if p["esa"] else 0


def awards(fam, year):
    """Schedule 3 paragraphs 12, 13, 15, 23 and 24, for the better choice of claimant:
    the disability premium, and the weekly component with the enhanced premium."""
    cp = [p for p in fam["ps"] if p["cp"]]
    group = {p["esa"] for p in cp}
    component = SPP.get(year, 50.35) if "support" in group else 29.05 if "wrag" in group and year <= 2017 else 0
    best = None
    for c in cp:
        premium = any(p["pip"] for p in cp) and not c["esa"]
        enhanced = c["esa"] == "support" and not any(p["pip"] == "pipdl" for p in cp)
        value = premium * (60 if len(cp) > 1 else 42) + enhanced * 25
        if best is None or value > best[0]:
            best = value, premium, component + enhanced * (EDP[len(cp) > 1].get(year, 21.8 if len(cp) == 1 else 31.1))
    return best[1:]


EDP = [{2015: 15.75, 2016: 15.75, 2017: 15.90, 2018: 16.40, 2019: 16.80, 2020: 17.10, 2021: 17.20, 2022: 17.75, 2023: 19.55, 2024: 20.85, 2025: 21.20},
       {2015: 22.60, 2016: 22.60, 2017: 22.85, 2018: 23.55, 2019: 24.10, 2020: 24.50, 2021: 24.60, 2022: 25.35, 2023: 27.90, 2024: 29.75, 2025: 30.25}]


def situation(homes, year, flag=False):
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, h in enumerate(homes):
        members = []
        for f, fam in enumerate(h["fams"]):
            names = []
            for j, p in enumerate(fam["ps"]):
                n = f"p{i}_{f}_{j}"
                names.append(n)
                child = bool(p.get("child") or p.get("qyp"))
                d = dict(
                    age=p["age"], is_male=p["male"], is_claimant_or_partner=p["cp"],
                    is_household_head=f == 0 and j == 0, is_benunit_head=j == 0,
                    is_liable_for_household_rent=p["liable"],
                    meets_lha_overnight_care_condition=p["care"],
                    is_child_who_cannot_share_bedroom=bool(p.get("own")),
                    is_member_of_couple_who_cannot_share_bedroom=bool(p.get("apart")),
                    is_looked_after_child=bool(p.get("placed")),
                    is_child_or_qualifying_young_person_for_child_benefit=child,
                    is_child_or_young_person_placed_with_family=bool(p.get("placed")),
                    employment_income=p["pay"], self_employment_income=p["se"], hours_worked=p["hours"] * 52,
                    esa_contrib_reported=esa(p, year), esa_includes_support_component=p["esa"] == "support",
                    private_pension_income=p["pension"], is_blind=p["pip"] == "blind",
                    dla_m_category="HIGHER" if p["pip"] == "dla" else "NONE",
                    pip_dl_category="ENHANCED" if p["pip"] == "pipdl" else "NONE",
                    housing_benefit_reported=int(j == 0 and not h["uc"] and fam["role"] in ("head", "joint")),
                    pip_m_category="STANDARD" if p["pip"] == "pip" else "NONE",
                    is_disabled_for_benefits=(j == 0 and awards(fam, year)[0]) if flag and not h["uc"] else p["ind"],
                    child_tax_credit_reported=int(j == 0 and fam["credits"] and not h["uc"]),
                    working_tax_credit_reported=int(j == 0 and fam["credits"] and not h["uc"]),
                    rent_paid_as_lodger=2600 if fam["role"] == "lodger" and j == 0 else 0,
                )
                if p.get("qyp"):
                    d["is_qualifying_young_person_for_universal_credit"] = True
                elif p["age"] < 25:
                    d["is_qualifying_young_person_for_universal_credit"] = False
                s["people"][n] = {k: {year: v} for k, v in d.items()}
            claims = fam["role"] in ("head", "joint")
            d = dict(
                would_claim_uc=h["uc"] and claims, claims_universal_credit=h["uc"] and claims,
                would_claim_uc_at_legacy_closure=False,
                would_claim_housing_benefit=not h["uc"] and claims, would_claim_pc=False,
                is_shared_ownership_tenancy=fam["shared"], meets_sanctuary_scheme_exemption=fam["sanct"],
            )
            if NEW:
                d["housing_benefit_protected_social_rent"] = protected(h, fam)
            else:
                d = {k: v for k, v in d.items() if k not in ("is_shared_ownership_tenancy", "meets_sanctuary_scheme_exemption")}
            s["benunits"][f"b{i}_{f}"] = {"members": names, **{k: {year: v} for k, v in d.items()}}
            members += names
        d = dict(country=h["nation"], tenure_type=h["tenure"], rent=h["rent"], num_bedrooms=h["rooms"])
        d["region"] = {"SCOTLAND": "SCOTLAND", "WALES": "WALES", "NORTHERN_IRELAND": "NORTHERN_IRELAND", "ENGLAND": "NORTH_EAST"}[h["nation"]]
        s["households"][f"h{i}"] = {"members": members, **{k: {year: v} for k, v in d.items()}}
    return s


def protected(h, fam):
    return 9000.0 if fam["prot"] and h["nation"] != "NORTHERN_IRELAND" and h["tenure"] in ("RENT_FROM_COUNCIL", "RENT_FROM_HA") and fam["role"] == "head" else 0.0


try:
    from policyengine_uk.utils import social_rent  # noqa: F401

    NEW = True
except ImportError:
    NEW = False
OUT = ["housing_benefit_entitlement", "uc_housing_costs_element", "housing_benefit", "universal_credit", "household_net_income"]
FACTS = ["housing_benefit_eligible_rent", "housing_benefit_non_dep_deductions", "housing_benefit_applicable_income", "housing_benefit_applicable_amount",
         "uc_non_dep_deductions", "housing_benefit_eligible", "housing_benefit_on_passporting_benefit", "uc_eligible_rent", "would_claim_uc_housing_costs_element", "uc_LHA_cap"]


STAT = OUT[:4] + ["benefit_cap_reduction", "working_tax_credit", "child_tax_credit", "income_support", "pension_credit", "council_tax_reduction", "winter_fuel_payment", "winter_heating_payment", "pawhp", "warm_home_discount", "best_start_foods", "free_school_meals", "income_tax", "national_insurance", "maintenance_loan"]


def neutral(sim, monkeypatch):
    for name in ("housing_benefit_entitlement", "uc_housing_costs_element"):
        for f in sim.tax_benefit_system.variables[name].formulas.values():
            if "rent_after_size_criteria" in f.__globals__:
                monkeypatch.setitem(f.__globals__, "rent_after_size_criteria", lambda b, p, q, rent, social, *, uc: rent)


def unguarded(sim, monkeypatch):
    for f in sim.tax_benefit_system.variables["housing_benefit_entitlement"].formulas.values():
        monkeypatch.setitem(f.__globals__, "_applicable_amount_too_low", lambda b, p: np.zeros(b.count, dtype=bool))


def law(homes, year, facts, kid=True):
    """HB: the claim's share of the rent after B13, less deductions, less 65% of income over
    the applicable amount with the children's amounts and the support component.
    UC: Schedule 4 paragraphs 34 to 36."""
    hb, uc, rows = [], [], []
    k = -1
    weeks = 52
    for i, h in enumerate(homes):
        liable = sum(p["liable"] for f in h["fams"] for p in f["ps"])
        social = h["tenure"] in ("RENT_FROM_COUNCIL", "RENT_FROM_HA")
        gb = h["nation"] != "NORTHERN_IRELAND"
        for f, fam in enumerate(h["fams"]):
            k += 1
            v = {n: float(facts[n][k]) for n in FACTS}
            tenant = fam["role"] in ("head", "joint")
            own = sum(p["liable"] and p["cp"] for p in fam["ps"])
            exempt = fam["shared"] or (fam["sanct"] and year >= 2022) or not gb or not social
            pension = any(p["age"] >= 67 and p["cp"] for p in fam["ps"])
            c = 1 if exempt or pension or not tenant else cut(h["rooms"], hb_rooms(h, f, year))
            rent = max(0, h["rent"]) * own / liable if tenant and social else v["housing_benefit_eligible_rent"]
            rent = rent * c
            if not exempt and not pension:
                rent = max(rent, protected(h, fam))
            kids = sum(not p["cp"] and not p.get("placed") and (p.get("child") or p.get("qyp") or False) for p in fam["ps"])
            if 2017 <= year <= 2025:
                kids = min(kids, 2)
            extra = kids * KID.get(year, 87.88) + awards(fam, year)[1]
            aa = v["housing_benefit_applicable_amount"] + (extra * weeks if kid else 0)
            award = rent - v["housing_benefit_non_dep_deductions"] - 0.65 * max(0, v["housing_benefit_applicable_income"] - aa)
            award = award if award >= 26 else 0
            hb.append(award if v["housing_benefit_eligible"] and social and tenant else None)
            sole = sum(x["role"] in ("head", "joint") for x in h["fams"]) == 1 and not any(p["liable"] and not p["cp"] for p in fam["ps"])
            c2 = 1 if exempt or not sole or not tenant else cut(h["rooms"], uc_rooms(h, f, year))
            r2 = max(0, h["rent"]) * own / liable if tenant else 0
            uc.append(max(0, r2 * c2 - v["uc_non_dep_deductions"]) if social and tenant and v["would_claim_uc_housing_costs_element"] else None)
            rows.append((i, f, c, c2, extra, rent, r2))
    return hb, uc, rows


def tell(h):
    fams = "; ".join(f"{f['role']}{'/shared' * f['shared']}{'/sanct' * f['sanct']}{'/prot' * f['prot']} " + ",".join(
        f"{p['age']}{'m' if p['male'] else 'f'}{'L' if p['liable'] else ''}{'c' if p['care'] else ''}{'P' if p.get('placed') else ''}{'O' if p.get('own') else ''}{'A' if p.get('apart') else ''}{'S' if not p['cp'] else ''}{('$%d' % p['pay']) if p['pay'] else ''}{p['esa'] or ''}{p['pip']}{'I' if p['ind'] else ''}{p['pension'] or ''}{p['se'] or ''}" for p in f["ps"]) for f in h["fams"])
    return f"{h['nation'][:3]} {h['tenure'][-7:]} rent {h['rent']} rooms {h['rooms']} {'UC' if h['uc'] else 'HB'} [{fams}]"


def run(homes, year, monkeypatch, off, entries=None, flag=False):
    from policyengine_uk import Simulation

    s = situation(homes, year, flag)
    with monkeypatch.context() as m:
        sim = Simulation(situation=s)
        if off == "head":
            unguarded(sim, m)
        elif off:
            neutral(sim, m)
        if entries:
            for name, values in entries.items():
                own = np.array(sim.calculate(name, year), dtype=float)
                sim2 = {}
                for (b, unit), v, o in zip(s["benunits"].items(), values, own):
                    unit[name] = {year: float(o if v is None else v)}
            sim = Simulation(situation=s)
        out = {n: np.array(sim.calculate(n, year), dtype=float) for n in OUT}
        out["stat"] = {n: np.array(sim.calculate(n, year), dtype=float) for n in STAT}
        out["facts"] = {n: np.array(sim.calculate(n, year), dtype=float) for n in FACTS}
        return out


@pytest.mark.parametrize("year", YEARS)
def test_table(year, monkeypatch):
    homes = draw(year)
    fams = [(i, f) for i, h in enumerate(homes) for f in range(len(h["fams"]))]
    try:
        main = run(homes, year, monkeypatch, True)
    except Exception as e:
        pytest.fail(f"@{year} CRASH {type(e).__name__} {str(e)[:300]}", pytrace=False)
    digest = hashlib.sha1(b"".join(np.round(main[n], 2).astype("<f8").tobytes() for n in OUT)).hexdigest()[:12]
    line = f"@{year} homes {len(homes)} fams {len(fams)} main {digest}"
    if NEW:
        now = run(homes, year, monkeypatch, False)
        head = run(homes, year, monkeypatch, "head")
        facts = run(homes, year, monkeypatch, False, flag=True)["facts"]
        lhb, luc, rows = law(homes, year, facts)
        lhb0, _, _ = law(homes, year, head["facts"], kid=False)
        right = run(homes, year, monkeypatch, False, {"housing_benefit_entitlement": lhb, "uc_housing_costs_element": luc})
        guard = [k for k in range(len(fams)) if abs(now[OUT[2]][k] - head[OUT[2]][k]) > 0.005]
        gone = [k for k in guard if abs(now[OUT[2]][k] - right[OUT[2]][k]) > abs(head[OUT[2]][k] - right[OUT[2]][k]) + 0.02]
        exact = [k for k in gone if abs(head[OUT[2]][k] - right[OUT[2]][k]) < 0.06]
        bad_hb = [k for k in range(len(fams)) if lhb0[k] is not None and homes[fams[k][0]]["rent"] > 0 and abs(head[OUT[0]][k] - lhb0[k]) > 0.05]
        bad_uc = [k for k in range(len(fams)) if luc[k] is not None and now[OUT[3]][k] > 0 and abs(now[OUT[1]][k] - luc[k]) > 0.05]
        moved = [k for k in range(len(fams)) if any(abs(now[n][k] - main[n][k]) > 0.005 for n in OUT[2:4])]
        elem = [k for k in range(len(fams)) if any(abs(now[n][k] - main[n][k]) > 0.005 for n in OUT[:2])]
        mh = sorted({fams[k][0] for k in moved})
        never = [i for i in {fams[k][0] for k in elem} if homes[i]["nation"] == "NORTHERN_IRELAND" or homes[i]["tenure"] in ("RENT_PRIVATELY", "OWNED_OUTRIGHT") or (homes[i]["rooms"] == 0 and not any(f["prot"] for f in homes[i]["fams"]))]
        far, near, late, tapered = {}, 0, [], 0
        for i in mh:
            ks = [k for k in moved if fams[k][0] == i]
            tapered += any(facts["housing_benefit_applicable_income"][k] > facts["housing_benefit_applicable_amount"][k] and main[OUT[2]][k] > 0 for k in ks)
            worse = [k for k in ks if any(abs(now[n][k] - right[n][k]) > abs(main[n][k] - right[n][k]) + 0.02 for n in OUT[2:4])]
            for k in worse:
                fam = homes[i]["fams"][fams[k][1]]
                gap = [n for n, t in (("child", any(p.get("child") or p.get("qyp") for p in fam["ps"])), ("support", any(p["esa"] for p in fam["ps"])), ("pip", any(p["pip"] for p in fam["ps"]))) if t]
                tag = "+".join(gap) if gap and now["facts"]["housing_benefit_applicable_income"][k] > now["facts"]["housing_benefit_applicable_amount"][k] else "OTHER"
                e = sum(abs(now[n][k] - right[n][k]) - abs(main[n][k] - right[n][k]) for n in OUT[2:4])
                far.setdefault(tag, []).append(e)
                if tag == "OTHER" or not late or e > late[0]:
                    late = [e, f"{tell(homes[i])} fam {fams[k][1]} main {main[OUT[2]][k] + main[OUT[3]][k]:.2f} now {now[OUT[2]][k] + now[OUT[3]][k]:.2f} law {right[OUT[2]][k] + right[OUT[3]][k]:.2f}"]
            near += not worse
        d = {n: now[n] - main[n] for n in OUT[2:4]}
        line += f" | element moved {len(elem)} fams, must-not {len(never)}; paid moved {len(mh)} homes ({tapered} tapered HB), up {sum(int((v > 0.005).sum()) for v in d.values())} max {max(v.max() for v in d.values()):.2f}, down {sum(int((v < -0.005).sum()) for v in d.values())} max {-min(v.min() for v in d.values()):.2f} | cut wrong HB {len(bad_hb)} UC {len(bad_uc)} | homes no worse {near}, families further " + ", ".join(f"{t} {len(v)} max {max(v):.2f}" for t, v in sorted(far.items()))
        kinds = {}
        for k in moved:
            ps, cps = homes[fams[k][0]]["fams"][fams[k][1]]["ps"], None
            cps = [p for p in ps if p["cp"]]
            key = ("couple" if len(cps) > 1 else "single") + ("+child" if any(p.get("child") or p.get("qyp") for p in ps) else "") + ("+grown" if any(p.get("grown") for p in ps) else "") + ("+esa" if any(p["esa"] for p in cps) else "") + ("+award" if any(p["pip"] for p in cps) else "") + ("+loss" if any(p["se"] < 0 for p in cps) else "")
            kinds[key] = kinds.get(key, 0) + 1
        line += " | KINDS " + ",".join(f"{a}={b}" for a, b in sorted(kinds.items()))
        line += f" | guard keeps rent for {len(guard)}, head nearer law in {len(gone)}, head exactly right in {len(exact)}"
        for k in (exact[:2] or gone[:1]):
            line += f" %% {tell(homes[fams[k][0]])} fam {fams[k][1]} main {main[OUT[2]][k]:.2f} head {head[OUT[2]][k]:.2f} now {now[OUT[2]][k]:.2f} law {right[OUT[2]][k]:.2f} inc {now['facts'][FACTS[2]][k]:.2f} aa {now['facts'][FACTS[3]][k]:.2f}"
        if late:
            line += " || " + late[1]
        for k in bad_hb[:1] + bad_uc[:1]:
            line += f" ## {tell(homes[fams[k][0]])} fam {fams[k][1]} HB now {now[OUT[0]][k]:.2f} law0 {lhb0[k] or 0:.2f} UC {now[OUT[1]][k]:.2f} law {luc[k] or 0:.2f}"
    if NEW:
        for n in STAT:
            d = now["stat"][n] - main["stat"][n]
            if abs(d).max() > 0.005:
                line += f" ;;STAT {n} up {int((d > 0.005).sum())} down {int((d < -0.005).sum())} maxup {max(0, d.max()):.2f} maxdown {max(0, -d.min()):.2f}"
        line += " ;;WHERE " + " ".join(sorted({homes[i]["nation"][:3] + "/" + homes[i]["tenure"][-7:] for i in mh}))
    pytest.fail(line, pytrace=False)


def test_rises(monkeypatch):
    lines = []
    for year in YEARS:
        homes = draw(year)
        fams = [(i, f) for i, h in enumerate(homes) for f in range(len(h["fams"]))]
        main, now = run(homes, year, monkeypatch, True), run(homes, year, monkeypatch, False)
        up = [k for k in range(len(fams)) if any(now[n][k] - main[n][k] > 0.005 for n in OUT[:4])]
        plain = [k for k in up if not protected(homes[fams[k][0]], homes[fams[k][0]]["fams"][fams[k][1]])]
        net = np.flatnonzero(now[OUT[4]] - main[OUT[4]] > 0.005)
        bare = [i for i in net if not any(protected(homes[i], f) for f in homes[i]["fams"])]
        wrong = [k for k in range(len(fams)) if (abs(now[OUT[2]][k] - main[OUT[2]][k]) > 0.005 and homes[fams[k][0]]["uc"]) or (abs(now[OUT[3]][k] - main[OUT[3]][k]) > 0.005 and not homes[fams[k][0]]["uc"])]
        lines.append(f"@UP {year} rises {len(up)} without protection {len(plain)}; net income rises {len(net)} homes, without protection {len(bare)}; wrong benefit {len(wrong)}")
        for n in ("warm_home_discount",):
            d = now["stat"][n] - main["stat"][n]
            for i in np.flatnonzero(abs(d) > 0.005):
                ks = [k for k in range(len(fams)) if len(d) == len(homes) and fams[k][0] == i or len(d) == len(fams) and k == i]
                lines.append(f"@UP   {n} {d[i]:+.0f} {tell(homes[fams[ks[0]][0]]) if ks else i} HB {[(round(main[OUT[2]][k], 2), round(now[OUT[2]][k], 2)) for k in ks]}")
    pytest.fail("\n".join(lines), pytrace=False)
