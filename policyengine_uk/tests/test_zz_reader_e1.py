"""Throwaway reader's test: prints tables and fails on purpose. Not for merging."""

import math

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

SYS = CountryTaxBenefitSystem()
V = "housing_costs_minimum_guarantee_addition"
COST = "pension_credit_eligible_housing_costs"
W7 = {"age": 45, "weekly_hours": 35, "employment_income": 700 * 52}


def sim(ppl, bus, hhs, year, reform=None):
    w = lambda g: {k: {a: (b if a == "members" else {year: b}) for a, b in v.items()} for k, v in g.items()}
    return Simulation(situation={"people": w(ppl), "benunits": w(bus), "households": w(hhs)}, **({"reform": reform} if reform else {}))


def home(people, families, house=None, year=2026, **kw):
    """families: name -> (members, inputs)"""
    bus = {k: {"members": m, "claims_all_entitled_benefits": True, **x} for k, (m, x) in families.items()}
    h = {"h": {"members": list(people), "region": "NORTH_EAST", "tenure_type": "OWNED_OUTRIGHT", "council_tax": 1500.0, **(house or {})}}
    return sim(people, bus, h, year, **kw)


def show(name, s, year=2026):
    f = lambda v: np.round(np.asarray(s.calculate(v, year), float) / 52, 2).tolist()
    return (f"HOME {name}: addition {f(V)} PC {f('pension_credit')} GC {f('guarantee_credit')} HB {f('housing_benefit')} HBded {f('housing_benefit_non_dep_deductions')} "
            f"HBind {f('household_benefits_individual_non_dep_deduction')} inunit {s.calculate('is_benefit_unit_non_dependant_for_legacy_benefits', year).tolist()}")


OWNER = {"age": 70, "state_pension": 200 * 52, "is_household_head": True}
RENT = lambda r: {"rent": r * 52.0, "tenure_type": "RENT_FROM_HA"}


def test_homes():
    c = lambda x: {COST: x * 52.0}
    R = []
    lod = {"age": 50, "rent_paid_as_lodger": 80 * 52, "employment_income": 300 * 52, "weekly_hours": 35}
    one = lambda a, cost=150, house=None, own=None, fam=None: home({"o": {**OWNER, **(own or {})}, "a": a}, {"o": (["o"], c(cost)), "a": (["a"], fam or {})}, house)
    R.append(show("lodger alone", one(lod)))
    R.append(show("lodger + own son 25 on 700, one family", home({"o": OWNER, "l": lod, "s": {**W7, "age": 25}}, {"o": (["o"], c(150)), "l": (["l", "s"], {})})))
    R.append(show("lodger + own son 25 idle, one family", home({"o": OWNER, "l": lod, "s": {"age": 25}}, {"o": (["o"], c(150)), "l": (["l", "s"], {"claims_all_entitled_benefits": False})})))
    R.append(show("lodger known not relative + son 25 on 700", home({"o": OWNER, "l": {**lod, "householder_relationship": "NOT_CLOSE_RELATIVE", "householder_rent_agreement_type": "COMMERCIAL"}, "s": {**W7, "age": 25}}, {"o": (["o"], c(150)), "l": (["l", "s"], {})})))
    R.append(show("lodger couple, one pays", home({"o": OWNER, "l": lod, "s": {**W7, "age": 48}}, {"o": (["o"], c(150)), "l": (["l", "s"], {})})))
    sis = {"age": 72, "state_pension": 210 * 52}
    for claim in (True, False):
        for cost2 in (0, 30):
            R.append(show(f"joint tenants, sister cost {cost2}, HB claimed {claim}", home({"o": OWNER, "b": sis}, {"o": (["o"], {**c(30), "would_claim_housing_benefit": claim}), "b": (["b"], {**c(cost2), "liable_for_share_of_household_rent": True, "would_claim_housing_benefit": claim})}, RENT(100))))
    R.append(show("joint tenant working on 700, no cost", home({"o": OWNER, "b": W7}, {"o": (["o"], c(150)), "b": (["b"], {"liable_for_share_of_household_rent": True})}, RENT(100))))
    R.append(show("joint tenants + son idle, both costs", home({"o": OWNER, "b": sis, "s": {"age": 45}}, {"o": (["o"], c(30)), "b": (["b"], {**c(30), "liable_for_share_of_household_rent": True}), "s": (["s"], {})}, RENT(100))))
    R.append(show("joint tenants + son idle, only owner claims HB", home({"o": OWNER, "b": sis, "s": {"age": 45}}, {"o": (["o"], c(30)), "b": (["b"], {**c(30), "liable_for_share_of_household_rent": True, "would_claim_housing_benefit": False}), "s": (["s"], {})}, RENT(100))))
    R.append(show("tenant by benunit_rent in owned home", one(W7, fam={"benunit_rent": 80 * 52.0})))
    for r in (0, 1, 10, 100, 131.45, 200):
        R.append(show(f"rent {r} cost 150 son 700", one(W7, house=RENT(r) if r else None)))
    R.append(show("rent 100 cost 150 son 700 HB not claimed", home({"o": OWNER, "a": W7}, {"o": (["o"], {**c(150), "would_claim_housing_benefit": False}), "a": (["a"], {})}, RENT(100))))
    for inc in (250, 300, 350):
        R.append(show(f"owner income {inc} rent 10 cost 150 son 700", one(W7, house=RENT(10), own={"state_pension": inc * 52})))
        R.append(show(f"owner income {inc} rent 0 cost 150 son 700", one(W7, own={"state_pension": inc * 52})))
    for cap in (9000, 15000, 17000, 25000):
        R.append(show(f"savings {cap} income 215 rent 100 cost 60 son idle", one({"age": 45}, 60, {**RENT(100), "savings": float(cap)}, {"state_pension": 215 * 52})))
    for k in ("TERTIARY", "UPPER_SECONDARY"):
        R.append(show(f"student 21 current_education {k}", one({"age": 21, "current_education": k})))
    R.append(show("student 21 in_HE", one({"age": 21, "in_HE": True})))
    R.append(show("student 21 is_in_full_time_education rent 100", one({"age": 21, "is_in_full_time_education": True}, house=RENT(100))))
    own = lambda a, o=None, house=None, cost=150: home({"o": {**OWNER, **(o or {})}, "a": a}, {"o": (["o", "a"], c(cost))}, house)
    R.append(show("own family son 45 on 700", own(W7)))
    R.append(show("own family son 45 on 700 lodger commercial", own({**W7, "pays_rent_to_householder": True})))
    R.append(show("own family son 45 on 700 rent paid 80", own({**W7, "rent_paid_as_lodger": 80 * 52})))
    R.append(show("own family son 45 on 700 rent paid 80 CLOSE", own({**W7, "rent_paid_as_lodger": 80 * 52, "householder_relationship": "CLOSE_RELATIVE"})))
    R.append(show("own family grandchild 18 not in education", own({"age": 18})))
    R.append(show("own family grandchild 19 in education", own({"age": 19, "current_education": "UPPER_SECONDARY", "is_in_full_time_education": True})))
    R.append(show("own family son 700 rent 100", own(W7, house=RENT(200))))
    R.append(show("own family sons 45 and 40 both 700", home({"o": OWNER, "a": W7, "b": {**W7, "age": 40}}, {"o": (["o", "a", "b"], c(300))})))
    R.append(show("close relative couple, wife pays rent", home({"o": OWNER, "a": W7, "b": {**W7, "age": 44, "employment_income": 0, "weekly_hours": 0, "rent_paid_as_lodger": 4160, "householder_relationship": "CLOSE_RELATIVE"}}, {"o": (["o"], c(150)), "a": (["a", "b"], {})})))
    R.append(show("joint owners A, B; B's son 45 on 700 in B's family", home({"o": OWNER, "b": sis, "s": W7}, {"o": (["o"], c(100)), "b": (["b", "s"], c(50))})))
    R.append(show("co-owner brother pays no costs", one(sis)))
    R.append(show("HB reported, own", one(W7, own={"housing_benefit_reported": 100.0})))
    R.append(show("away on operations rent 200", one({**W7, "is_away_on_armed_forces_operations": True}, house=RENT(200))))
    R.append(show("working-age tenant head on HB, pensioner owner-family second", home({"t": {"age": 50, "is_household_head": True, "housing_benefit_reported": 50 * 52}, "o": {"age": 70, "state_pension": 200 * 52}, "s": {"age": 45}}, {"t": (["t"], {"claims_all_entitled_benefits": False}), "o": (["o"], {**c(30), "would_claim_housing_benefit": False, "liable_for_share_of_household_rent": True}), "s": (["s"], {})}, RENT(100))))
    pytest.fail("\n" + "\n".join(R), pytrace=False)


REGIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]


def scale(year):
    p = SYS.parameters(f"{year}-04-30").gov.dwp.housing_benefit.non_dep_deduction.amount
    return [float(t) for t in p.thresholds], [float(a) for a in p.amounts]


def drawn(year, n, seed):
    r = np.random.default_rng(seed * 1000 + year)
    pick = lambda *a: a[int(r.integers(0, len(a)))]
    t, _ = scale(year)
    pay = [0] + [round(x, 2) * 52 for x in t[1:]] + [round(x, 2) * 52 - 1 for x in t[1:]] + [5200, 700 * 52]
    P, B, H = {}, {}, {}
    for h in range(n):
        names = []
        rent = float(pick(0, 0, 60, 130, 260)) * 52

        def adult(k):
            p = {"age": int(pick(17, 18, 21, 24, 25, 45, 58, 72)), "employment_income": float(pick(*pay)), "weekly_hours": float(pick(0, 15, 16, 35)), "self_employment_income": float(pick(0, 0, 0, -3000, 5000)), "savings_interest_income": float(pick(0, 0, 250))}
            if p["age"] == 72:
                p["state_pension"] = 52.0 * int(pick(0, 120, 230))
            if p["age"] < 25 and r.random() < 0.25:
                p["in_HE"] = True
            return p

        # owner's family: single or couple, perhaps with a grown-up child inside it
        mem = [f"h{h}o0"] + ([f"h{h}o1"] if r.random() < 0.4 else [])
        for i, k in enumerate(mem):
            P[k] = {"age": int(pick(68, 73, 85)), "state_pension": 52.0 * int(pick(100, 180, 230)), "is_claimant_or_partner": True, "is_household_head": i == 0}
            if r.random() < 0.05:
                P[k]["is_blind"] = True
        names += mem
        if r.random() < 0.3:
            k = f"h{h}oc"
            P[k] = {**adult(k), "is_claimant_or_partner": False}
            P[k]["age"] = max(20, min(58, P[k]["age"])); P[k].pop("state_pension", None)
            mem = mem + [k]; names.append(k)
        B[f"h{h}o"] = {"members": mem, "claims_all_entitled_benefits": True, COST: float(pick(20, 60.01, 150, 250)) * 52, "would_claim_housing_benefit": bool(r.random() < 0.7)}
        for f in range(int(pick(0, 1, 1, 2))):
            kind = pick("kin", "kin", "kin", "relrent", "lodger", "jointowner")
            mem = []
            for a in range(1 + int(r.random() < 0.4)):
                k = f"h{h}f{f}a{a}"
                P[k] = {**adult(k), "is_claimant_or_partner": True, "is_household_head": False}
                if kind == "jointowner":
                    P[k] = {"age": 70, "state_pension": 52.0 * int(pick(100, 230)), "is_claimant_or_partner": True, "is_household_head": False}
                if a:
                    P[k]["age"] = max(18, P[mem[0]]["age"]); 
                    if P[mem[0]]["age"] == 17: P[mem[0]]["age"] = 18
                if a == 0 and kind in ("relrent", "lodger"):
                    P[k]["rent_paid_as_lodger"] = 70 * 52.0
                    if kind == "relrent":
                        P[k]["householder_relationship"] = "CLOSE_RELATIVE"
                mem.append(k)
            if kind == "kin":
                for c in range(int(pick(0, 0, 1, 2))):
                    k = f"h{h}f{f}c{c}"
                    P[k] = {"age": int(r.integers(1, 15)), "is_claimant_or_partner": False}
                    mem.append(k)
            B[f"h{h}f{f}"] = {"members": mem, "claims_all_entitled_benefits": bool(kind == "jointowner" or r.random() < 0.7)}
            if kind == "jointowner":
                B[f"h{h}f{f}"][COST] = float(pick(10, 50.5, 150)) * 52
            names += mem
        H[f"h{h}"] = {"members": names, "region": str(pick(*REGIONS)), "tenure_type": "RENT_FROM_HA" if rent else "OWNED_OUTRIGHT", "rent": rent, "council_tax": 1500.0, "savings": float(pick(0, 0, 9000, 17000))}
    return P, B, H


FAM = ("universal_credit", "child_benefit", "child_tax_credit", "working_tax_credit", "income_support", "pension_credit")


@pytest.mark.parametrize("year", [2015, 2018, 2021, 2024, 2026, 2030])
def test_law(year):
    P, B, H = drawn(year, 150, 5)
    for p in P.values():
        if p["age"] >= 17:
            p["current_education"] = "TERTIARY" if p.get("in_HE") else "NOT_IN_EDUCATION"
    s = sim(P, B, H, year)
    B0 = {k: {**v, COST: 0.0} for k, v in B.items()}
    z = sim(P, B0, H, year)
    fam = lambda S, v: dict(zip(B, np.asarray(S.calculate(v, year), float)))
    per = lambda S, v: dict(zip(P, np.asarray(S.calculate(v, year), float)))
    got = fam(s, V)
    F = {v: fam(z, v) for v in FAM + ("universal_credit_pre_benefit_cap", "housing_benefit_eligible", "guarantee_credit")}
    F1 = {v: fam(s, v) for v in ("housing_benefit_eligible", "housing_benefit", "housing_benefit_non_dep_deductions", "pension_credit", "guarantee_credit")}
    F0 = {v: fam(z, v) for v in ("housing_benefit", "pension_credit")}
    Q = {v: per(z, v) for v in ("is_on_pension_credit", "is_on_income_support", "uc_individual_earned_income", "state_pension")}
    ind = per(s, "household_benefits_individual_non_dep_deduction")
    t, amt = scale(year)
    n, bad, both, hb_moved, hbn = 0, {}, 0, 0, 0
    for h in H:
        fams = [b for b in B if b.startswith(h + "o") or b.startswith(h + "f")]
        costs = {b: round(B[b][COST] * 100) for b in fams if B[b].get(COST)}
        blind = lambda b: any(P[m].get("is_blind") for m in B[b]["members"])
        o = h + "o"
        # Housing Benefit deducts for the household's non-dependants if the tenant (always the owner's family) claims it.
        def charge(m, b, single):
            p = P[m]
            if p["age"] < 18 or p.get("in_HE") or Q["is_on_pension_credit"][m]:
                return 0
            if not single and p["age"] < 25 and (Q["is_on_income_support"][m] or (F["universal_credit_pre_benefit_cap"][b] > 0 and Q["uc_individual_earned_income"][m] <= 0)):
                return 0
            who = [m] if single else [x for x in B[b]["members"] if P[x].get("is_claimant_or_partner")]
            g = sum(P[x]["employment_income"] + max(0, P[x]["self_employment_income"]) + P[x]["savings_interest_income"] + Q["state_pension"][x] for x in who)
            if not single:
                g += sum(F[v][b] for v in FAM)
            if p["weekly_hours"] < 16 or Q["is_on_income_support"][m]:
                return amt[0]
            return amt[max(i for i, x in enumerate(t) if g / 52 >= x - 6e-3)]
        units = []
        for b in fams:
            extra = [m for m in B[b]["members"] if m.endswith("oc")]
            units += [(charge(m, b, True), "own") for m in extra]
            if b in costs:
                continue
            ad = [m for m in B[b]["members"] if P[m].get("is_claimant_or_partner")]
            if any(P[m].get("rent_paid_as_lodger") and P[m].get("householder_relationship") != "CLOSE_RELATIVE" for m in ad):
                continue
            units.append((max(charge(m, b, False) for m in ad), "fam"))
        rented = H[h]["rent"] > 0
        hb = lambda S: rented and B[o]["would_claim_housing_benefit"] and S["housing_benefit_eligible"][o] and not blind(o)
        for b in costs:
            n += 1
            wk = math.ceil(costs[b] / 52 - 1e-9)
            def want(S):
                left = [] if hb(S) else units
                ded = 0
                for a, _ in left:
                    q = round(a * 100) if abs(a * 100 - round(a * 100)) < 1e-3 else a * 100
                    ded += q if len(costs) == 1 else math.floor(q * costs[b] / sum(costs.values()) + 0.5)
                return wk / 100 if blind(b) else max(0, wk - ded) / 100
            w = want(F)
            if abs(w - got[b] / 52) > 0.011:
                tag = "capital" if abs(want(F1) - got[b] / 52) <= 0.011 else "other"
                bad.setdefault(tag, []).append((b, round(w, 2), round(got[b] / 52, 2), units, "rent", H[h]["rent"] / 52))
            if units and hb(F1) and F1["housing_benefit_non_dep_deductions"][b] > 0 and got[b] / 52 < wk / 100 - 0.011:
                both += 1
        if F["guarantee_credit"][o] > 0:
            hbn += 1
            hb_moved += abs(F1["housing_benefit"][o] - F0["housing_benefit"][o]) > 0.01
    dn = np.asarray(s.calculate("household_net_income", year) - z.calculate("household_net_income", year), float)
    dpc = np.array([F1["pension_credit"][b] - F0["pension_credit"][b] for b in B])
    idle = [b for b in B if not B[b].get(COST)]
    moved = sum(abs(F1[v][b] - F0[v][b]) > 0.01 for v in ("housing_benefit", "pension_credit") for b in idle)
    low = [(list(H)[i], round(dn[i], 2)) for i in np.argsort(dn)[:3] if dn[i] < -0.01]
    rows = [f"LAW {year}: families {n}, off { {k: len(v) for k, v in bad.items()} }; deducted twice {both}; HB moved among those already on GC {hb_moved} of {hbn}; net up {int((dn > .01).sum())} down {int((dn < -.01).sum())} {low}; PC down {int((dpc < -.01).sum())}; other families moved {moved} of {len(idle)}"]
    for k, v in bad.items():
        rows += [f"   {k}: family, want, got, units {x}" for x in v[:4]]
        for x in v[:2] if k == "other" else []:
            h = x[0].split("o")[0]
            for b in (b for b in B if b.startswith(h + "o") or b.startswith(h + "f")):
                rows.append(f"      {b} { {a: c for a, c in B[b].items()} } HBelig {F['housing_benefit_eligible'][b]} HBded {F1['housing_benefit_non_dep_deductions'][b] / 52:.2f} ded0 {z.calculate('housing_benefit_non_dep_deductions', year)[list(B).index(b)] / 52:.2f} HB {F1['housing_benefit'][b] / 52:.2f} erent {z.calculate('housing_benefit_eligible_rent', year)[list(B).index(b)] / 52:.2f}")
                rows += [f"         {m} {P[m]} ind {ind[m] / 52:.2f}" for m in B[b]["members"]]
    pytest.fail("\n" + "\n".join(rows), pytrace=False)


def test_loser():
    year = 2021
    P, B, H = drawn(year, 150, 5)
    R = []
    B0 = {k: {**v, COST: 0.0} for k, v in B.items()}
    s, z = sim(P, B, H, year), sim(P, B0, H, year)
    i = list(H).index("h101")
    for b in B:
        if b.startswith("h101o") or b.startswith("h101f"):
            R.append(f"{b} {B[b]}"); R += [f"   {m} {P[m]}" for m in B[b]["members"]]
    R.append(str(H["h101"]))
    for v in SYS.variables:
        var = SYS.variables[v]
        if var.value_type not in (float, bool, int) or var.definition_period != "year":
            continue
        try:
            a, c = np.asarray(s.calculate(v, year), float), np.asarray(z.calculate(v, year), float)
        except Exception:
            continue
        keys = {"person": list(P), "benunit": list(B), "household": list(H)}.get(var.entity.key)
        if keys is None or len(keys) != len(a):
            continue
        for k, x, y in zip(keys, a, c):
            if (k == "h101" or k.startswith("h101o") or k.startswith("h101f")) and abs(x - y) > 0.01:
                R.append(f"LOSER {v} {k}: without costs {y:.2f} with {x:.2f}")
    pytest.fail("\n" + "\n".join(R[:88]), pytrace=False)


def test_students():
    R = []
    for a in ({"age": 30, "current_education": "TERTIARY"}, {"age": 30, "current_education": "TERTIARY", "is_in_full_time_education": True}, {"age": 18, "employment_income": 400 * 52, "weekly_hours": 35}, {"age": 18}, {"age": 18, "current_education": "NOT_IN_EDUCATION"}, {"age": 18, "is_in_full_time_education": True}):
        for r in (0, 200):
            R.append(show(f"STUDENT {a} rent {r}", home({"o": OWNER, "a": a}, {"o": (["o"], {COST: 150 * 52.0}), "a": (["a"], {"claims_all_entitled_benefits": False})}, RENT(r) if r else None)))
    lod = {"age": 50, "rent_paid_as_lodger": 80 * 52, "employment_income": 300 * 52, "weekly_hours": 35, "householder_relationship": "NOT_CLOSE_RELATIVE"}
    c = {COST: 150 * 52.0}
    R.append(show("LODGER alone", home({"o": OWNER, "l": lod}, {"o": (["o"], c), "l": (["l"], {})})))
    for a in ({**W7, "age": 25}, {"age": 25}, {"age": 26, "weekly_hours": 35, "employment_income": 300 * 52}):
        R.append(show(f"LODGER + son {a}", home({"o": OWNER, "l": lod, "s": a}, {"o": (["o"], c), "l": (["l", "s"], {"claims_all_entitled_benefits": False})})))
    pytest.fail("\n" + "\n".join(R), pytrace=False)


STARTS = [V, "housing_benefit", "pension_credit", "council_tax_benefit", "universal_credit", "is_on_pension_credit", "housing_benefit_non_dep_deductions", "housing_benefit_eligible", "savings_credit", "household_net_income", "hbai_household_net_income", "uc_non_dep_deductions", "child_benefit", "income_tax", "housing_benefit_assessable_capital", "minimum_guarantee", "winter_fuel_allowance", "gov_spending"]


@pytest.mark.parametrize("year,reform", [(2016, None), (2026, None), (2026, {"gov.dwp.housing_benefit.non_dep_deduction.age_threshold": {"2015-01-01.2035-12-31": 25}, "gov.dwp.pension_credit.guarantee_credit.minimum_guarantee.SINGLE": {"2015-01-01.2035-12-31": 260}})])
def test_order(year, reform):
    d = drawn(year, 60, 9)
    CHECK = (V, "pension_credit", "housing_benefit", "universal_credit", "council_tax_benefit", "household_net_income", "housing_benefit_non_dep_deductions")
    base, rows = None, []
    for v in STARTS:
        if v not in SYS.variables:
            rows.append(f"ORDER {year} no variable {v}"); continue
        s = sim(*d, year, reform=reform)
        s.calculate(v, year)
        r = [np.asarray(s.calculate(x, year), float) for x in CHECK]
        if base is None:
            base = r
        diff = {c: (int((np.abs(a - b) > 0.01).sum()), round(float(np.abs(a - b).max()), 2)) for c, a, b in zip(CHECK, r, base) if np.abs(a - b).max() > 0.01}
        rows.append(f"ORDER {year} reform {bool(reform)} first {v}: differs {diff}")
    pytest.fail("\n" + "\n".join(rows), pytrace=False)
