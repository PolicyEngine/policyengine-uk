"""Throwaway comparison of drawn homes. Not for merging."""

import hashlib
import os
from random import Random

import numpy as np
import pytest

YEARS = list(range(2013, 2031))
N = 130
SPP = {2013: 34.80, 2014: 35.75, 2015: 36.20, 2016: 36.20, 2017: 36.55, 2018: 37.65, 2019: 38.55, 2020: 39.20, 2021: 39.40, 2022: 40.60, 2023: 44.70, 2024: 47.70, 2025: 48.50, 2026: 50.35}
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
    r = Random(77_000 + year)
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
                p["pay"] = p["se"] = p["esa"] = p["hours"] = 0
            pay = r.choice([0, 0, 0, r.randint(5, 45) * 500, r.randint(5, 45) * 500])
            if group == "work" and pay:
                ps[0]["pay"], ps[0]["hours"] = pay, r.choice([10, 16, 24, 30, 37])
            if group == "work" and not pay and r.random() < 0.15 and ps[0]["age"] >= 25:
                ps[0]["esa"] = 1
            if group == "work" and not pay and not ps[0]["esa"] and r.random() < 0.08:
                ps[0]["se"] = -r.randint(1, 60) * 100
            if couple and year >= 2017 and r.random() < 0.1:
                ps[r.choice([0, 1])]["apart"] = True
            fams.append(dict(role=role, ps=ps, couple=couple, group=group,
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


def situation(homes, year):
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
                    esa_contrib_reported=round(52 * (SPP.get(year, 50.35) + 73.10), 2) if p["esa"] else 0,
                    housing_benefit_reported=int(j == 0 and not h["uc"] and fam["role"] in ("head", "joint")),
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


def neutral(sim, monkeypatch):
    for name in ("housing_benefit_entitlement", "uc_housing_costs_element"):
        for f in sim.tax_benefit_system.variables[name].formulas.values():
            if "rent_after_size_criteria" in f.__globals__:
                monkeypatch.setitem(f.__globals__, "rent_after_size_criteria", lambda b, p, q, rent, social, *, uc: rent)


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
            extra = kids * KID.get(year, 87.88) + (SPP.get(year, 50.35) if any(p["esa"] for p in fam["ps"]) else 0)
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
        f"{p['age']}{'m' if p['male'] else 'f'}{'L' if p['liable'] else ''}{'c' if p['care'] else ''}{'P' if p.get('placed') else ''}{'O' if p.get('own') else ''}{'A' if p.get('apart') else ''}{'S' if not p['cp'] else ''}{('$%d' % p['pay']) if p['pay'] else ''}{'E' if p['esa'] else ''}{p['se'] or ''}" for p in f["ps"]) for f in h["fams"])
    return f"{h['nation'][:3]} {h['tenure'][-7:]} rent {h['rent']} rooms {h['rooms']} {'UC' if h['uc'] else 'HB'} [{fams}]"


def run(homes, year, monkeypatch, off, entries=None):
    from policyengine_uk import Simulation

    s = situation(homes, year)
    with monkeypatch.context() as m:
        sim = Simulation(situation=s)
        if off:
            neutral(sim, m)
        if entries:
            for name, values in entries.items():
                own = np.array(sim.calculate(name, year), dtype=float)
                sim2 = {}
                for (b, unit), v, o in zip(s["benunits"].items(), values, own):
                    unit[name] = {year: float(o if v is None else v)}
            sim = Simulation(situation=s)
        out = {n: np.array(sim.calculate(n, year), dtype=float) for n in OUT}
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
    lines = [f"@{year} homes {len(homes)} families {len(fams)} mainhash {digest} sums " + " ".join(f"{main[n].sum():.2f}" for n in OUT)]
    if NEW:
        now = run(homes, year, monkeypatch, False)
        lhb, luc, rows = law(homes, year, now["facts"])
        lhb0, _, _ = law(homes, year, now["facts"], kid=False)
        right = run(homes, year, monkeypatch, False, {"housing_benefit_entitlement": lhb, "uc_housing_costs_element": luc})
        # The cut alone, leaving older gaps in the applicable amount aside.
        bad_hb = [k for k in range(len(fams)) if lhb0[k] is not None and abs(now[OUT[0]][k] - lhb0[k]) > 0.05]
        bad_uc = [k for k in range(len(fams)) if luc[k] is not None and homes[fams[k][0]]["uc"] and abs(now[OUT[1]][k] - luc[k]) > 0.05]
        moved = [k for k in range(len(fams)) if any(abs(now[n][k] - main[n][k]) > 0.005 for n in OUT[:4])]
        mh = sorted({fams[k][0] for k in moved})
        never = [i for i in mh if homes[i]["nation"] == "NORTHERN_IRELAND" or homes[i]["tenure"] in ("RENT_PRIVATELY", "OWNED_OUTRIGHT") or (homes[i]["rooms"] == 0 and not any(f["prot"] for f in homes[i]["fams"]))]
        tot = lambda o, n: np.bincount([a for a, _ in fams], weights=o[n], minlength=len(homes))
        far, near = {}, 0
        for i in mh:
            em = abs(tot(main, OUT[2])[i] - tot(right, OUT[2])[i]) + abs(tot(main, OUT[3])[i] - tot(right, OUT[3])[i])
            en = abs(tot(now, OUT[2])[i] - tot(right, OUT[2])[i]) + abs(tot(now, OUT[3])[i] - tot(right, OUT[3])[i])
            nm, nn = abs(main[OUT[4]][i] - right[OUT[4]][i]), abs(now[OUT[4]][i] - right[OUT[4]][i])
            famfar = [k for k in range(len(fams)) if fams[k][0] == i and any(abs(now[n][k] - right[n][k]) > abs(main[n][k] - right[n][k]) + 0.02 for n in OUT[2:4])]
            if en > em + 0.02 or nn > nm + 0.02 or famfar:
                gap = [rows[k][4] > 0 and now["facts"]["housing_benefit_applicable_income"][k] > now["facts"]["housing_benefit_applicable_amount"][k] for k in famfar]
                kids = [any(p.get("child") or p.get("qyp") for p in homes[i]["fams"][fams[k][1]]["ps"]) for k in famfar]
                tag = "child" if famfar and all(gap) and any(kids) else "support" if famfar and all(gap) else "OTHER"
                far.setdefault(tag, []).append((i, en - em, nn - nm))
            else:
                near += en < em - 0.02 or nn < nm - 0.02
        up = [k for k in moved if now[OUT[2]][k] + now[OUT[3]][k] > main[OUT[2]][k] + main[OUT[3]][k] + 0.005]
        dn = [k for k in moved if now[OUT[2]][k] + now[OUT[3]][k] < main[OUT[2]][k] + main[OUT[3]][k] - 0.005]
        lines.append(f"  moved {len(moved)} fam {len(mh)} homes; paid up {len(up)} down {len(dn)}; must-not {len(never)}; HB cut wrong {len(bad_hb)} UC cut wrong {len(bad_uc)}; nearer {near}; further " + ", ".join(f"{t} {len(v)} (max {max(x[1] for x in v):.2f})" for t, v in far.items()))
        for tag, v in far.items():
            for i, e, nn in sorted(v, key=lambda x: -x[1])[: 3 if tag == "OTHER" else 1]:
                ks = [k for k in range(len(fams)) if fams[k][0] == i]
                lines.append(f"  far {tag} +{e:.2f}/{nn:.2f} {tell(homes[i])} main {[round(float(main[OUT[2]][k] + main[OUT[3]][k]), 2) for k in ks]} now {[round(float(now[OUT[2]][k] + now[OUT[3]][k]), 2) for k in ks]} law {[round(float(right[OUT[2]][k] + right[OUT[3]][k]), 2) for k in ks]}")
        for k in bad_hb[:2]:
            lines.append(f"  HB? {tell(homes[fams[k][0]])} fam {fams[k][1]} now {now[OUT[0]][k]:.2f} law {lhb0[k]:.2f} main {main[OUT[0]][k]:.2f} rooms {hb_rooms(homes[fams[k][0]], fams[k][1], year)}")
        for k in bad_uc[:2]:
            lines.append(f"  UC? {tell(homes[fams[k][0]])} fam {fams[k][1]} now {now[OUT[1]][k]:.2f} law {luc[k]:.2f} main {main[OUT[1]][k]:.2f} rooms {uc_rooms(homes[fams[k][0]], fams[k][1], year)}")
    pytest.fail("\n".join(lines), pytrace=False)


def hand(year, people, units, home, **kw):
    return year, people, units, home


def four(rooms, year=2015):
    ppl = {}
    for n, age, rep in [("A", 48, 3900), ("son", 26, 0), ("B", 39, 7800), ("nondep", 30, 0)]:
        ppl[n] = dict(age=age, is_household_head=n == "A", is_claimant_or_partner=n != "son", is_liable_for_household_rent=n != "nondep", meets_lha_overnight_care_condition=n == "son", housing_benefit_reported=rep)
    u = {"A": dict(members=["A", "son"], benunit_rent=7800), "B": dict(members=["B"], benunit_rent=7800), "nondep": dict(members=["nondep"], benunit_rent=0)}
    for n in u:
        u[n].update(housing_benefit_applicable_income=0, would_claim_housing_benefit=n != "nondep", would_claim_uc=False)
    return year, ppl, u, dict(region="NORTH_EAST", tenure_type="RENT_FROM_COUNCIL", rent=15600, num_bedrooms=rooms)


def parent_son(rooms, year, nation="ENGLAND", care=("son",)):
    ppl = {n: dict(age=a, is_household_head=n == "parent", is_claimant_or_partner=n == "parent", is_liable_for_household_rent=True, meets_lha_overnight_care_condition=n in care, housing_benefit_reported=int(n == "parent")) for n, a in (("parent", 48), ("son", 26))}
    return year, ppl, {"b": dict(members=list(ppl), housing_benefit_applicable_income=0, would_claim_uc=False)}, dict(country=nation, tenure_type="RENT_FROM_COUNCIL", rent=10400, num_bedrooms=rooms)


def single(year, rooms, rent, person, unit=None, **home):
    ppl = {"p": dict(person)}
    kids = ppl["p"].pop("kids", 0)
    for c in range(kids):
        ppl[f"c{c}"] = dict(age=8)
    return year, ppl, {"b": dict(members=list(ppl), **(unit or {}))}, dict(dict(local_authority="MAIDSTONE", tenure_type="RENT_FROM_COUNCIL", rent=rent, num_bedrooms=rooms), **home)


HB = dict(would_claim_uc=False, claims_universal_credit=False, would_claim_uc_at_legacy_closure=False)
CASES = {"four adults, 5 rooms": four(5), "four adults, 6 rooms": four(6), "four adults, 7 rooms": four(7), "four adults, 5 rooms, 2017": four(5, 2017), "four adults, 6 rooms, 2017": four(6, 2017)}
for y in (2013, 2014, 2015, 2016, 2017, 2024):
    for q in (3, 4, 5):
        CASES[f"parent+liable son, {q} rooms, {y}"] = parent_son(q, y)
    CASES[f"parent+liable son both care, 4 rooms, {y}"] = parent_son(4, y, care=("parent", "son"))
CASES["parent+son NI 5 rooms 2018"] = parent_son(5, 2018, "NORTHERN_IRELAND")
lone = dict(age=35, employment_income=12000, hours_worked=20 * 52, housing_benefit_reported=1, kids=1)
for y in (2015, 2016, 2018, 2022, 2024, 2025, 2026):
    for q in (2, 3):
        CASES[f"lone parent 12000 pay, 8000 rent, {q} rooms, {y}"] = single(y, q, 8000, lone, HB)
esa = dict(age=45, esa_contrib_reported=7186.40, housing_benefit_reported=1)
for q in (1, 2):
    CASES[f"support-group ESA 6000 rent {q} rooms 2024"] = single(2024, q, 6000, esa, HB)
    CASES[f"support-group ESA+PIP mob+flag 6000 rent {q} rooms 2024"] = single(2024, q, 6000, dict(esa, pip_m_category="STANDARD", is_disabled_for_benefits=True), HB)
    CASES[f"same, 8h 5200 pay, {q} rooms 2024"] = single(2024, q, 6000, dict(esa, pip_m_category="STANDARD", is_disabled_for_benefits=True, employment_income=5200, hours_worked=416), HB)
CASES["description: single 62, 2 rooms"] = single(2026, 2, 9600, dict(age=62))
CASES["NI single 62 unearned 14004"] = single(2026, 2, 9600, dict(age=62), dict(uc_unearned_income=14004), country="NORTHERN_IRELAND", local_authority="BELFAST")
CASES["NI same, 1 room"] = single(2026, 1, 9600, dict(age=62), dict(uc_unearned_income=14004), country="NORTHERN_IRELAND", local_authority="BELFAST")


def test_hand():
    from policyengine_uk import Simulation

    names = ["housing_benefit_entitlement", "housing_benefit", "uc_housing_costs_element", "universal_credit", "housing_benefit_applicable_income", "housing_benefit_applicable_amount", "housing_benefit_non_dep_deductions", "child_tax_credit", "household_net_income"]
    lines = ["@HAND " + "|".join(n[:24] for n in names)]
    for label, (year, people, units, home) in CASES.items():
        wrap = lambda d: {k: v if k == "members" else {year: v} for k, v in d.items()}
        s = dict(people={k: wrap(v) for k, v in people.items()}, benunits={k: wrap(v) for k, v in units.items()}, households={"h": dict(wrap(home), members=list(people))})
        try:
            sim = Simulation(situation=s)
            lines.append(f"  {label}: " + "|".join(",".join(f"{float(x):.2f}" for x in sim.calculate(n, year)) for n in names))
        except Exception as e:
            lines.append(f"  {label}: {type(e).__name__} {str(e)[:120]}")
    if NEW:
        # An entry for 2026 only, read in later years.
        s = single(2026, 2, 9600, dict(age=62), dict(housing_benefit_protected_social_rent=12000, housing_benefit_applicable_income=0))
        wrap = lambda d: {k: v if k == "members" else {2026: v} for k, v in d.items()}
        sit = dict(people={k: wrap(v) for k, v in s[1].items()}, benunits={k: wrap(v) for k, v in s[2].items()}, households={"h": dict(wrap(s[3]), members=list(s[1]))})
        sim = Simulation(situation=sit)
        lines.append("  protected 12000 entered for 2026 only: " + ",".join(f"{y} {float(sim.calculate('housing_benefit_entitlement', y)[0]):.2f}" for y in (2026, 2027, 2028)))
    pytest.fail("\n".join(lines), pytrace=False)


def test_reform(monkeypatch):
    if not NEW:
        return
    from policyengine_uk import Scenario, Simulation

    homes, lines = draw(2025), []
    s = situation(homes, 2025)
    main = run(homes, 2025, monkeypatch, True)
    for one, two in ((0, 0), (0.3, 0.5)):
        sim = Simulation(situation=s, scenario=Scenario(parameter_changes={"gov.dwp.social_rent.one_spare": one, "gov.dwp.social_rent.two_or_more_spare": two}))
        got = {n: np.array(sim.calculate(n, 2025), dtype=float) for n in OUT}
        lines.append(f"@REFORM {one},{two}: families off main {sum(abs(got[n] - main[n]).max() > 0.005 for n in OUT[:4])} outputs; HB {int((abs(got[OUT[0]] - main[OUT[0]]) > 0.005).sum())} UC {int((abs(got[OUT[1]] - main[OUT[1]]) > 0.005).sum())}")
    pytest.fail("\n".join(lines), pytrace=False)
