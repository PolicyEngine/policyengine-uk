"""Throwaway: prints tables for a review. Not for merging."""
import hashlib
import numpy as np
import pytest
from policyengine_uk import CountryTaxBenefitSystem, Simulation

INPUT = "is_barred_from_carer_support_payment_by_education"
SAME = "partners_care_for_same_severely_disabled_person"
HAS = INPUT in CountryTaxBenefitSystem().variables
PV = ["carers_allowance", "carer_support_payment_pre_couple_limit", "carer_support_payment_pre_overlap", "carer_support_payment", "scottish_carer_supplement",
      "is_entitled_to_carer_benefit", "uc_has_regular_and_substantial_caring_responsibilities", "uc_carer_element_included_for_claimant"]
BV = [SAME, "uc_carer_element", "universal_credit", "pension_credit", "carer_premium", "housing_benefit", "council_tax_reduction",
      "council_tax_reduction_carer_premium", "carer_minimum_guarantee_addition"]
HV = ["household_net_income"]


def build(homes, year, reform=None, bar=True):
    people, bus, hhs = {}, {}, {}
    for i, h in enumerate(homes):
        members = []
        for b, unit in enumerate(h["units"]):
            names = []
            for j, p in enumerate(unit["people"]):
                q = dict(p)
                b_ = q.pop("bar", None)
                if HAS and bar and b_ is not None:
                    q[INPUT] = b_
                n = f"p{i}_{b}_{j}"
                people[n] = {k: {year: v} for k, v in q.items()}
                names.append(n)
            bus[f"b{i}_{b}"] = {"members": names, **{k: {year: v} for k, v in unit.get("bu", {}).items()}}
            members += names
        hhs[f"h{i}"] = {"members": members, **{k: {year: v} for k, v in h["hh"].items()}}
    return Simulation(situation={"people": people, "benunits": bus, "households": hhs}, reform=reform)


def draw(seed, n):
    r = np.random.default_rng(seed)
    c = lambda *v: v[r.integers(len(v))]
    homes = []
    for _ in range(n):
        units = []
        for u in range(c(1, 1, 2)):
            ppl = []
            for a in [c(15, 16, 17, 18, 19, 20, 40, 66, 70)] + ([c(16, 18, 19, 19, 20, 25, 45, 70)] if r.random() < 0.7 else []):
                ppl.append({
                    "age": a, "care_hours": c(0, 34.99, 35, 35, 40), "carers_allowance_reported": c(0, 0, 4000),
                    "employment_income": c(0, 0, 0, -100, 0.01, 10608, 10608.52, 30000), "self_employment_income": c(0, 0, 0, -500, 3000),
                    "would_claim_carers_allowance": c(True, True, True, False), "cares_for_severely_disabled_person": c(True, True, True, False),
                    "is_in_full_time_education_for_carers_allowance": c(False, False, True), "uc_limited_capability_for_WRA": c(False, False, True),
                    "esa_contrib_reported": c(0, 0, 0, 3000, 4500), "is_claimant_or_partner": True, "bar": c(True, True, False)})
            if r.random() < 0.25:
                ppl.append({"age": c(0, 5, 12)})
            bu = {}
            if len([p for p in ppl if "bar" in p]) == 2 and r.random() < 0.5:
                bu[SAME] = c(True, True, False)
            units.append({"people": ppl, "bu": bu})
        homes.append({"units": units, "hh": {"region": c("SCOTLAND", "SCOTLAND", "SCOTLAND", "NORTH_EAST", "WALES", "NORTHERN_IRELAND"),
                                             "council_tax": c(0, 1500), "rent": c(0, 6000)}})
    return homes


R = "gov.social_security_scotland.carer_support_payment."



def elect(ppl, cand):
    """One award for a couple: larger, then reported, then head (elder), then elder, then first."""
    top = max(cand)
    ok = [i for i in range(2) if cand[i] > 0 and cand[i] >= top]
    if not ok:
        return None
    ok = [i for i in ok if ppl[i]["carers_allowance_reported"] > 0] or ok
    return ok


def draw2(seed, n):
    r = np.random.default_rng(seed)
    c = lambda *v: v[r.integers(len(v))]
    homes = []
    for _ in range(n):
        y = {"age": c(16, 17, 18, 19, 19), "bar": True, "carers_allowance_reported": c(4000, 4000, 0)}
        e = {"age": c(17, 19, 20, 25, 40, 64, 70), "bar": c(False, False, True), "carers_allowance_reported": c(0, 0, 0, 4000)}
        for p in (y, e):
            p.update({"care_hours": c(35, 35, 35, 40, 34.99), "employment_income": c(0, 0, 0, 5000, 10608, 10608.52), "self_employment_income": c(0, 0, 0, -500),
                      "is_in_full_time_education_for_carers_allowance": c(False, False, True), "uc_limited_capability_for_WRA": c(False, False, True),
                      "esa_contrib_reported": c(0, 0, 0, 3000, 4500), "is_claimant_or_partner": True})
        ppl = [y, e] if r.random() < 0.5 else [e, y]
        if r.random() < 0.3:
            ppl.append({"age": 5})
        homes.append({"units": [{"people": ppl, "bu": {SAME: c(True, True, True, False)}}], "hh": {"region": "SCOTLAND", "council_tax": 1500, "rent": c(0, 6000)}})
    return homes


SHOW = PV + BV + ["is_uc_eligible", "uc_LCWRA_element", "esa_contrib", "child_benefit", "income_tax", "benefit_cap_reduction"]


def test_moves():
    run(lambda year: draw2(9000 + year, 500), [], 3)


def test_wide():
    run(lambda year: draw(7000 + year, 700), [], 2)


def run(fn, _, k):
    out, cat, bad, untouched, SIM = [], {}, {}, 0, {}
    for year in (2024, 2025, 2026, 2029):
        homes = fn(year)
        a, b = build([{**h, "units": [{**u, "people": [{**p, "bar": False} if "bar" in p else p for p in u["people"]]} for u in h["units"]]} for h in homes], year), build(homes, year)
        g = lambda s, n: np.asarray(s.calculate(n, year), dtype=float)
        SIM[year] = (a, b, homes)
        A = {n: g(a, n) for n in PV + BV + HV + ["is_benunit_head", "is_uc_assessed_claimant", "uc_LCWRA_element"]}
        B = {n: g(b, n) for n in A}
        pi = bi = 0
        for h, home in enumerate(homes):
            d = B["household_net_income"][h] - A["household_net_income"][h]
            tags = []
            for u in home["units"]:
                n = len(u["people"])
                ads = [k for k, p in enumerate(u["people"]) if "bar" in p]
                ppl = [u["people"][k] for k in ads]
                ix = [pi + k for k in ads]
                same = A[SAME][bi] > 0
                if same != (B[SAME][bi] > 0):
                    bad["same flag moved"] = bad.get("same flag moved", 0) + 1
                c0 = [A["carer_support_payment_pre_couple_limit"][i] for i in ix]
                barred = [p["bar"] and p["age"] < 20 for p in ppl]
                c1 = [0 if x else c for x, c in zip(barred, c0)]
                pre0 = [A["carer_support_payment_pre_overlap"][i] for i in ix]
                pre1 = [B["carer_support_payment_pre_overlap"][i] for i in ix]
                inc = [B["uc_carer_element_included_for_claimant"][i] > 0 for i in ix]
                inc0 = [A["uc_carer_element_included_for_claimant"][i] > 0 for i in ix]
                if len(ix) == 2 and same:
                    ok = elect(ppl, c1)
                    if ok and len(ok) == 2:
                        hd = [i for i in ok if A["is_benunit_head"][ix[i]] > 0] or ok
                        ok = [min(hd, key=lambda i: (-ppl[i]["age"], i))]
                    exp = [c1[i] if ok and i in ok else 0 for i in range(2)]
                else:
                    exp = c1
                if any(abs(x - y) > 0.01 for x, y in zip(exp, pre1)):
                    bad["award not as by hand"] = bad.get("award not as by hand", 0) + 1
                moved = len(ix) == 2 and same and any(barred[i] and pre0[i] > 0 and pre1[1 - i] > 0 for i in range(2))
                if moved and any(inc[i] and pre1[i] == 0 for i in range(2)):
                    bad["moved, element with other partner"] = bad.get("moved, element with other partner", 0) + 1
                if len(ix) == 2 and same and sum(inc) > 1:
                    bad["two elements, one person"] = bad.get("two elements, one person", 0) + 1
                if len(ix) == 2 and same and not moved:
                    for nm, P, I in (("off", pre0, inc0), ("on", pre1, inc)):
                        if any(P[i] > 0 and P[1 - i] == 0 and I[1 - i] and not I[i] for i in range(2)):
                            key = f"input {nm}: no move, award and element split"
                            bad[key] = bad.get(key, 0) + 1
                if any(barred[i] and c0[i] > 0 for i in range(len(ix))):
                    lost_el = B["uc_carer_element"][bi] - A["uc_carer_element"][bi]
                    tags.append(("couple-one" if same else "couple-two") if len(ix) == 2 else "single")
                    tags[-1] += (" moved" if moved else (" not elected" if len(ix) == 2 and same and all(pre0[i] == 0 or not barred[i] for i in range(2)) else " ended"))
                    tags[-1] += " element" + ("+" if lost_el > 0.01 else "-" if lost_el < -0.01 else "=")
                pi += n
                bi += 1
            if not tags:
                untouched += 1
                if d != 0:
                    bad["no barred award but income moved"] = bad.get("no barred award but income moved", 0) + 1
                continue
            if home["hh"]["region"] != "SCOTLAND" or year < 2025:
                bad["outside Scotland or 2025"] = bad.get("outside Scotland or 2025", 0) + 1
            cat.setdefault(" & ".join(sorted(tags)) if len(tags) == 1 else "two families", []).append((round(d, 2), f"{year} h{h}"))
    for kk, v in sorted(cat.items()):
        ds = [x[0] for x in v]
        out.append(f"{kk}: n {len(v)} lose {sum(x < 0 for x in ds)} same {sum(x == 0 for x in ds)} gain {sum(x > 0 for x in ds)} ")
    out += [f"untouched homes {untouched}", f"checks {bad}"]
    allv = sorted((float(x[0]), x[1], kk) for kk, v in cat.items() for x in v)
    for d, key, kk in allv[:k] + allv[-k:]:
        year, h = int(key[:4]), int(key.split("h")[1])
        a, b, homes = SIM[year]
        keep = ("age", "care_hours", "carers_allowance_reported", "employment_income", "bar", "esa_contrib_reported", "uc_limited_capability_for_WRA", "is_in_full_time_education_for_carers_allowance")
        out.append(f"{d} {key} [{kk}] " + str([[tuple(p.get(q) for q in keep) for p in u["people"]] for u in homes[h]["units"]]) + str(homes[h]["hh"]))
        ch = []
        for n in [x for x in SHOW if x in a.tax_benefit_system.variables]:
            ent = a.tax_benefit_system.variables[n].entity.key
            sizes = [sum(len(u["people"]) if ent == "person" else 1 for u in x["units"]) if ent != "household" else 1 for x in homes]
            o = sum(sizes[:h])
            f = lambda s: [round(float(q), 2) for q in np.asarray(s.calculate(n, year), dtype=float)[o:o + sizes[h]]]
            if f(a) != f(b):
                ch.append(f"{n} {f(a)}>{f(b)}")
        out.append("   " + "; ".join(ch))
    pytest.fail("\n".join(out), pytrace=False)
