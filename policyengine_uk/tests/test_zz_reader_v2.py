"""Throwaway reader's tables for Pension Credit housing costs."""
import copy, random
import numpy as np, pytest
from policyengine_uk import Simulation

ADD, COST = "housing_costs_minimum_guarantee_addition", "pension_credit_eligible_housing_costs"

def build(people, fams, year=2026, country="ENGLAND", reform=None, **hh):
    return Simulation(reform=reform, situation={
        "people": {k: {a: {year: b} for a, b in v.items()} for k, v in people.items()},
        "benunits": {k: {"members": m, "claims_all_entitled_benefits": {year: True}, **{a: {year: b} for a, b in x.items()}} for k, (m, x) in fams.items()},
        "households": {"h": {"members": list(people), "country": {year: country}, "tenure_type": {year: "OWNED_OUTRIGHT"}, **{a: {year: b} for a, b in hh.items()}}}})

def wk(sim, v, y=2026): return [round(float(x) / 52, 2) for x in np.asarray(sim.calculate(v, y))]

def test_a_cases():
    rows = []
    def show(tag, sim, y=2026):
        try: rows.append(f"{tag}: addition {wk(sim, ADD, y)} guarantee credit {wk(sim, 'guarantee_credit', y)} pc {wk(sim, 'pension_credit', y)}")
        except Exception as e: rows.append(f"{tag}: CRASH {e!r}"[:380])
    o = {"age": 70, "state_pension": 52 * 200}; c = {COST: 52 * 150}
    # Partner on statutory pay: joint gross income counts it (para 14(4)); law band from the joint sum.
    for name in ("statutory_maternity_pay", "statutory_sick_pay", "statutory_paternity_pay"):
        for amt in (0, 194):
            show(f"son £250/35h, partner {name} £{amt}", build({"o": o, "s": {"age": 35, "weekly_hours": 35, "employment_income": 250 * 52}, "w": {"age": 34, name: amt * 52}}, {"b": (["o"], c), "n": (["s", "w"], {})}))
    show("son £250/35h, partner private pension £194", build({"o": o, "s": {"age": 35, "weekly_hours": 35, "employment_income": 250 * 52}, "w": {"age": 56, "private_pension_income": 194 * 52}}, {"b": (["o"], c), "n": (["s", "w"], {})}))
    show("son £150 pay + £60 sick pay, 35h", build({"o": o, "s": {"age": 35, "weekly_hours": 35, "employment_income": 150 * 52, "statutory_sick_pay": 60 * 52}}, {"b": (["o"], c), "n": (["s"], {})}))
    # Who is the household head must not matter.
    m = {"age": 90, "state_pension": 52 * 300}
    show("owner 70, mother 90 £300 pension", build({"o": o, "m": m}, {"b": (["o"], c), "n": (["m"], {})}))
    show("same, owner flagged head", build({"o": {**o, "is_household_head": True}, "m": {**m, "is_household_head": False}}, {"b": (["o"], c), "n": (["m"], {})}))
    show("owner 70, brother 72 £300 pension", build({"o": o, "m": {"age": 72, "state_pension": 52 * 300}}, {"b": (["o"], c), "n": (["m"], {})}))
    for h in (True, False):
        show(f"owner 70, son 45 works £700; owner head={h}", build({"o": {**o, "is_household_head": h}, "m": {"age": 45, "weekly_hours": 35, "employment_income": 700 * 52, "is_household_head": not h}}, {"b": (["o"], c), "n": (["m"], {})}))
    # Calculated, not reported, awards of the non-dependant.
    show("nondep 75 on calculated PC", build({"o": {**o, "is_household_head": True}, "m": {"age": 75, "state_pension": 52 * 100, "is_household_head": False}}, {"b": (["o"], c), "n": (["m"], {})}))
    show("nondep 24 on calculated UC", build({"o": o, "m": {"age": 24}}, {"b": (["o"], c), "n": (["m"], {})}))
    # Lodger, tenant with HB, couple, own adult child, NI, mixed-age and working age.
    show("lodger", build({"o": o, "m": {"age": 40, "rent_paid_as_lodger": 5200, "weekly_hours": 35, "employment_income": 20000}}, {"b": (["o"], c), "n": (["m"], {})}))
    show("council tenant with charges", build({"o": o, "m": {"age": 40}}, {"b": (["o"], {COST: 520}), "n": (["m"], {})}, rent=5200, tenure_type="RENT_FROM_COUNCIL"))
    show("couple, son 30 in own family", build({"o": o, "q": {"age": 69}, "m": {"age": 30}}, {"b": (["o", "q", "m"], c)}))
    show("NI", build({"o": o}, {"b": (["o"], c)}, country="NORTHERN_IRELAND"))
    show("working age with costs", build({"o": {"age": 40}}, {"b": (["o"], c)}))
    show("negative cost", build({"o": o}, {"b": (["o"], {COST: -520})}))
    s = build({"o": o, "m": {"age": 40}}, {"b": (["o"], c), "n": (["m"], {})}); show("2026 inputs in 2027", s, 2027)
    s = build({"o": {"age": 70, "state_pension": 52 * 100}}, {"b": (["o"], {COST: 52 * 20})}, 2015); show("2015", s, 2015)
    show("reform guarantee 260", build({"o": o}, {"b": (["o"], {COST: 1040})}, reform={"gov.dwp.pension_credit.guarantee_credit.minimum_guarantee.SINGLE": {"2026-01-01.2030-12-31": 260.0}}))
    pytest.fail("\n".join(["TABLE A"] + rows))

def test_b_forecast_years():
    p = build({"o": {"age": 70}}, {"b": (["o"], {})}).tax_benefit_system.parameters; rows = []
    for y in (2015, 2021, 2025, 2026, 2027, 2028, 2030, 2033):
        q = p(y).gov.dwp; pc = q.pension_credit.guarantee_credit.non_dependant_deduction; hb = q.housing_benefit.non_dep_deduction.amount
        inc = np.array([0., 200., 300., 400., 500., 700.])
        rows.append(f"{y} PC {[round(float(x), 2) for x in pc.calc(inc)]} HB {[round(float(x), 2) for x in hb.calc(inc)]} HB edges {[round(float(x), 2) for x in hb.thresholds]} guarantee {round(float(q.pension_credit.guarantee_credit.minimum_guarantee.SINGLE), 2)}")
    pytest.fail("\n".join(["TABLE B"] + rows))

BANDS = [(605, 13145), (485, 11985), (365, 10520), (279, 6435), (192, 4685), (0, 2040)]
def test_c_drawn():
    """Owner is the eldest. Law's sum in pence against the model; then who loses when costs are entered."""
    rng = random.Random(3609); y = 2026; n = 400; S = {"people": {}, "benunits": {}, "households": {}}; exp = []; info = []
    for i in range(n):
        cost = rng.choice([0, 1000, 2039, 2040, 2041, 5000, 15000, 30000]); mem = [f"{i}o"]; ded = 0
        o = {"age": 92, "state_pension": 52 * rng.choice([0, 150, 200, 238, 238.01, 248, 300, 400]), "attendance_allowance": rng.choice([0, 0, 0, 4000]), "private_pension_income": rng.choice([0, 0, 1000]), "is_blind": rng.random() < .05}
        S["people"][f"{i}o"] = {k: {y: v} for k, v in o.items()}; S["benunits"][f"{i}a"] = {"members": [f"{i}o"], "claims_all_entitled_benefits": {y: True}, COST: {y: cost * .52}}
        if rng.random() < .3:
            S["people"][f"{i}p"] = {"age": {y: 88}, "state_pension": {y: 52 * rng.choice([0, 100, 184.9])}}; mem.append(f"{i}p"); S["benunits"][f"{i}a"]["members"] = list(mem)
        for f in range(rng.choice([0, 0, 1, 2])):
            ms = []; tot = 0; best = 0; row = []
            for a in range(rng.choice([1, 1, 2])):
                q = {"age": rng.choice([17, 18, 24, 40]) if not a else 40, "weekly_hours": rng.choice([0, 15, 16, 40]), "employment_income": 52 * rng.choice([0, 100, 191.99, 192, 279, 364.99, 485, 605]), "self_employment_income": rng.choice([0, 0, -3000, 2600]), "is_in_full_time_education": rng.random() < .1}
                k = f"{i}n{f}{a}"; S["people"][k] = {u: {y: v} for u, v in q.items()}; ms.append(k); row.append(q); tot += round(q["employment_income"] / 52 * 100) + max(0, q["self_employment_income"]) * 100 // 52
            for q in row:
                if q["age"] < 18 or q["is_in_full_time_education"]: continue
                d = next(v for t, v in BANDS if tot >= t * 100) if q["weekly_hours"] >= 16 else 2040
                best = max(best, d)
            ded += best; S["benunits"][f"{i}n{f}"] = {"members": ms}; mem += ms
        ex = o["attendance_allowance"] > 0 or o["is_blind"]
        exp.append(cost if ex else max(0, cost - ded)); info.append((cost, ded, ex))
        S["households"][str(i)] = {"members": mem, "country": {y: ["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"][i % 4]}, "tenure_type": {y: "OWNED_OUTRIGHT"}, "council_tax": {y: 1800}, "savings": {y: rng.choice([0, 12000])}}
    b = Simulation(situation=S); S0 = copy.deepcopy(S)
    for f in S0["benunits"].values(): f.pop(COST, None)
    a = Simulation(situation=S0); own = [j for j, k in enumerate(S["benunits"]) if k.endswith("a")]
    got = np.asarray(b.calculate(ADD, y), float)[own] / 52 * 100; bad = np.where(abs(got - np.array(exp)) > .51)[0]
    rows = [f"wrong {len(bad)} of {n}, positive {int((got > 0).sum())}: " + str([(info[i], round(got[i], 1), exp[i]) for i in bad[:6]])]
    vs = ("household_net_income", "guarantee_credit", "savings_credit", "pension_credit", "council_tax_benefit", "winter_fuel_allowance", "universal_credit")
    D = {v: np.asarray(b.calculate(v, y, map_to="household"), float) - np.asarray(a.calculate(v, y, map_to="household"), float) for v in vs}
    net = D[vs[0]]; rows.append(f"gain {int((net > .01).sum())} same {int((abs(net) <= .01).sum())} lose {int((net < -.01).sum())} min {net.min():.2f} max {net.max():.2f}; pension credit down {int((D['pension_credit'] < -.01).sum())}")
    for i in list(np.argsort(net)[:4]) + list(np.argsort(-net)[:4]): rows.append(f"{net[i]:.2f} {info[i]} " + " ".join(f"{v}:{D[v][i]:.2f}" for v in vs[1:] if abs(D[v][i]) > .01))
    pytest.fail("\n".join(["TABLE C"] + rows))
