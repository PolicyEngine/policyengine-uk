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

def test_a_more_cases():
    """The same non-dependant against the model's own Housing Benefit deduction for that person."""
    rows = []
    o = {"age": 70, "state_pension": 52 * 200, "is_household_head": True}; c = {COST: 52 * 150}
    def show(tag, son, others=None, kids=0):
        ppl = {"o": o, "s": {"age": 35, "is_household_head": False, **son}}
        for k, v in (others or {}).items(): ppl[k] = {**v, "is_household_head": False}
        for i in range(kids): ppl[f"c{i}"] = {"age": 5 + i, "is_household_head": False}
        sim = build(ppl, {"b": (["o"], c), "n": ([k for k in ppl if k != "o"], {})})
        rows.append(f"{tag}: addition {wk(sim, ADD)[0]} so deduction {150 - wk(sim, ADD)[0]:.2f}; HB scale for him {wk(sim, 'household_benefits_individual_non_dep_deduction')[1]}; his UC {wk(sim, 'universal_credit')[1]} child benefit {wk(sim, 'child_benefit')[1]}")
    w = {"weekly_hours": 35}
    show("£250, no partner", {**w, "employment_income": 13000})
    for name in ("private_pension_income", "statutory_maternity_pay", "statutory_sick_pay", "employment_income"):
        show(f"£250, partner 45 {name} £194", {**w, "employment_income": 13000}, {"w": {"age": 45, name: 194 * 52}})
    show("£250, two children", {**w, "employment_income": 13000}, None, 2)
    show("£350, two children", {**w, "employment_income": 350 * 52}, None, 2)
    show("£250, partner at home, two children", {**w, "employment_income": 13000}, {"w": {"age": 34}}, 2)
    show("not working, 24", {"age": 24})
    pytest.fail("\n".join(["TABLE A"] + rows))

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
                q = {"age": rng.choice([17, 18, 24, 40]) if len(ms) == -1 else rng.choice([24, 40]) if a else rng.choice([24, 40]), "weekly_hours": rng.choice([0, 15, 16, 40]), "employment_income": 52 * rng.choice([0, 100, 191.99, 192, 279, 364.99, 485, 605]), "self_employment_income": rng.choice([0, 0, -3000, 2600]), "is_in_full_time_education": rng.random() < .1}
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
