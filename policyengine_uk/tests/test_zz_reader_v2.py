"""Throwaway reader's tables for the State Pension deferral increase."""
import random
from fractions import Fraction as F
import numpy as np, pytest
from policyengine_uk import Simulation

INC = "state_pension_deferral_increase"

def law(kind, pence, weeks):
    """Whole pence a week. New: s.17 and reg 10. Old: Sch 5 paras 1-2, six-day periods."""
    weeks = max(0, weeks)
    if kind == "NEW":
        raw = F(pence) * weeks / 900
        return int(raw + F(1, 2)) if weeks and raw * 100 >= pence else 0
    if kind == "BASIC":
        each = int(F(pence, 500) + F(1, 2)); total = each * weeks
        return total if weeks and total * 100 >= pence else 0
    return 0

def single(year=2026, country="ENGLAND", reform=None, hh=None, **p):
    return Simulation(reform=reform, situation={
        "people": {"p": {k: {year: v} for k, v in p.items()}},
        "benunits": {"b": {"members": ["p"], "claims_all_entitled_benefits": {year: True}}},
        "households": {"h": {"members": ["p"], "country": {year: country}, **{k: {year: v} for k, v in (hh or {}).items()}}}})

def test_a_drawn_against_the_law():
    rng = random.Random(3608); rows = []
    for y in (2015, 2016, 2017, 2020, 2023, 2026, 2027, 2031):
        s = {"people": {}, "benunits": {}, "households": {}}; W = []; P = []
        for i in range(400):
            w = rng.choice([-3, 0, 1, 4, 5, 6, 8, 9, 10, 52, 53, 104, 520, 1500, rng.randint(1, 300)]); pn = rng.choice([1, 249, 250, 251, 18049, 18050, 18100, 24130, 24999, 25000, rng.randint(1, 40000), rng.randint(5000, 30000)])
            q = {"age": rng.choice([60, 65, 66, 67, 70, 76, 78, 79, 80, 90]), "state_pension_reported": pn * 52 / 100, "state_pension_weeks_deferred": w}
            s["people"][str(i)] = {k: {y: v} for k, v in q.items()}; W.append(w); P.append(pn)
            s["benunits"][str(i)] = {"members": [str(i)]}; s["households"][str(i)] = {"members": [str(i)], "country": {y: ["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"][i % 4]}}
        try:
            sim = Simulation(situation=s); kind = [str(getattr(k, "name", k)) for k in sim.calculate("state_pension_type", y).decode()] if hasattr(sim.calculate("state_pension_type", y), "decode") else [str(k) for k in sim.calculate("state_pension_type", y)]
            aa = np.asarray(sim.calculate("state_pension_age_addition", y), float)
            got = np.asarray(sim.calculate(INC, y), float)
            sp = np.asarray(sim.calculate("state_pension", y), float); rep = np.asarray(sim.calculate("state_pension_reported", y), float)
            exp = np.array([law(k, p - round(a * 100 / 52), w) * 52 / 100 for k, p, w, a in zip(kind, P, W, aa)])
            bad = np.where(abs(got - exp) > .02)[0]
            rows.append(f"{y} kinds { {k: kind.count(k) for k in set(kind)} } positive {int((got>0).sum())} wrong {len(bad)} sp!=reported+inc {int((abs(sp-rep-got)>.05).sum())} " + str([(kind[i], P[i], W[i], round(got[i]/52, 2), exp[i]/52) for i in bad[:4]]))
        except Exception as e: rows.append(f"{y} CRASH {e!r}"[:380])
    pytest.fail("\n".join(["TABLE A"] + rows))

def test_b_cases():
    rows = []
    def show(tag, sim, y=2026, vs=("state_pension", INC, "income_tax", "pension_credit", "carers_allowance", "carer_support_payment", "household_net_income")):
        try: rows.append(tag + ": " + " ".join(f"{v}={float(np.sum(sim.calculate(v, y))):.2f}" for v in vs))
        except Exception as e: rows.append(f"{tag}: CRASH {e!r}"[:380])
    full = 241.30 * 52
    for w in (0, 52): show(f"description weeks {w}", single(age=68, state_pension_reported=full, state_pension_weeks_deferred=w))
    for w in (0, 52): show(f"on Guarantee Credit weeks {w}", single(age=68, state_pension_reported=150 * 52, state_pension_weeks_deferred=w))
    for c in ("ENGLAND", "SCOTLAND"):
        for age in (68, 80):
            for w in (0, 52): show(f"carer {c} {age} £80 weeks {w}", single(country=c, age=age, state_pension_reported=80 * 52, care_hours=35, would_claim_carers_allowance=True, state_pension_weeks_deferred=w))
    show("direct state_pension", single(age=68, state_pension=full, state_pension_weeks_deferred=52))
    show("category D assessed", single(age=82, state_pension_reported=100 * 52, state_pension_use_assessed_category_d=True, state_pension_weeks_deferred=52))
    show("abolish SP", single(age=68, reform={"gov.contrib.abolish_state_pension": {"2026-01-01.2030-12-31": True}}, state_pension_reported=full, state_pension_weeks_deferred=52))
    show("SP up 10%", single(age=68, reform={"gov.dwp.state_pension.new_state_pension.amount": {"2026-01-01.2030-12-31": 265.43}}, state_pension_reported=full, state_pension_weeks_deferred=52))
    show("SP switched to 5 weeks per percent", single(age=68, reform={"gov.dwp.state_pension.deferral.new_weeks_per_percent": {"2026-01-01.2030-12-31": 5}}, state_pension_reported=full, state_pension_weeks_deferred=52))
    s = single(age=68, state_pension_reported=full, state_pension_weeks_deferred=52)
    show("2026 inputs read in 2027", s, 2027, ("state_pension_weeks_deferred", "state_pension_reported", "state_pension", INC))
    pytest.fail("\n".join(["TABLE B"] + rows))

def test_c_who_loses():
    rng = random.Random(77); s0 = {"people": {}, "benunits": {}, "households": {}}; n = 400; y = 2026; info = []
    for i in range(n):
        c = ["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"][i % 4]; mem = []
        for a in range(rng.choice([1, 2])):
            q = {"age": rng.choice([66, 68, 75, 80, 85]), "state_pension_reported": 52 * rng.choice([60, 150, 184.9, 200, 236, 238, 241.3]), "private_pension_income": rng.choice([0, 0, 500, 1500, 5000, 20000, 34000]),
                 "attendance_allowance": rng.choice([0, 0, 4000]), "care_hours": rng.choice([0, 0, 35]), "state_pension_weeks_deferred": rng.choice([9, 26, 52, 104]) if a == 0 else 0}
            s0["people"][f"{i}_{a}"] = {k: {y: v} for k, v in q.items()}; mem.append(f"{i}_{a}")
        rent = rng.choice([0, 5200, 8000])
        s0["benunits"][str(i)] = {"members": mem, "claims_all_entitled_benefits": {y: True}}
        s0["households"][str(i)] = {"members": mem, "country": {y: c}, "council_tax": {y: 1800}, "rent": {y: rent}, "tenure_type": {y: "RENT_FROM_COUNCIL" if rent else "OWNED_OUTRIGHT"}, "savings": {y: rng.choice([0, 12000, 20000])}}
        info.append((c, len(mem), [(int(q2["age"][y]), round(q2["state_pension_reported"][y] / 52, 2), q2["private_pension_income"][y], q2["state_pension_weeks_deferred"][y]) for q2 in (s0["people"][m] for m in mem)], rent))
    import copy
    s1 = copy.deepcopy(s0)
    for q in s0["people"].values(): q["state_pension_weeks_deferred"] = {y: 0}
    a, b = Simulation(situation=s0), Simulation(situation=s1)
    vs = ("household_net_income", INC, "income_tax", "pension_credit", "housing_benefit", "council_tax_benefit", "winter_fuel_allowance", "carers_allowance", "carer_support_payment", "savings_credit")
    D = {v: np.asarray(b.calculate(v, y, map_to="household"), float) - np.asarray(a.calculate(v, y, map_to="household"), float) for v in vs}
    net = D["household_net_income"]; rows = [f"gain {int((net>.01).sum())} same {int((abs(net)<=.01).sum())} lose {int((net<-.01).sum())}; taxed over 100%: {int((net<-.01).sum())}"]
    for i in np.argsort(net)[:10]:
        rows.append(f"{net[i]:.2f} {info[i]} " + " ".join(f"{v[:16]}:{D[v][i]:.2f}" for v in vs[1:] if abs(D[v][i]) > .01))
    rows.append("abs net above gross increase: " + str(int((net > D[INC] + .02).sum())))
    pytest.fail("\n".join(["TABLE C"] + rows))
