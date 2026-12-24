import sys, pathlib, importlib.util, itertools
import numpy as np, pytest
from policyengine_uk import Simulation
from policyengine_uk.model_api import *
spec = importlib.util.spec_from_file_location("props", pathlib.Path(__file__).with_name("test_student_income_properties.py"))
P = importlib.util.module_from_spec(spec); spec.loader.exec_module(P)
Y = 2026
L, G, N = P.STUDENT_INPUTS

def fam(adults, kids=(), place=None, ben=None, **hh):
    return {"people": [dict(a) for a in adults] + [{"age": k} for k in kids],
            "benunit": {"would_claim_uc": True, "claims_all_entitled_benefits": True, "uc_housing_costs_element": 0, "uc_deduction_rate": 0, **(ben or {})},
            "household": {"council_tax": 1800, "savings": 0, **(place or {"country": "ENGLAND"}), **hh}}

def situation(families, year=Y):
    ppl, bus, hhs = {}, {}, {}
    for i, f in enumerate(families):
        m = [f"p{i}_{j}" for j in range(len(f["people"]))]
        for n, p in zip(m, f["people"]): ppl[n] = {k: {year: v} for k, v in p.items()}
        bus[f"b{i}"] = {"members": m, **{k: {year: v} for k, v in f["benunit"].items()}}
        hhs[f"h{i}"] = {"members": m, **{k: {year: v} for k, v in f["household"].items()}}
    return {"people": ppl, "benunits": bus, "households": hhs}

def sim(families, year=Y, reform=None):
    return Simulation(situation=situation(families, year), **({"reform": reform} if reform is not None else {}))

def get(s, names, year=Y):
    return {n: np.array(s.calculate(n, year), dtype=float) for n in names}

SHOW = ["uc_maximum_amount", "uc_unearned_income", "uc_income_reduction", "universal_credit_pre_benefit_cap", "uc_benefit_cap_reduction", "uc_deductions", "universal_credit"]
LONDON = {"country": "ENGLAND", "region": "LONDON"}
OX = {"country": "ENGLAND", "region": "SOUTH_EAST", "local_authority": "OXFORD"}
SC = {"country": "SCOTLAND", "region": "SCOTLAND"}

def test_a_reviewer():
    out = []
    s = sim([fam([{"age": 35, L: 2600, N: 1}], (5, 8), ben={"uc_unearned_income": 0})])
    out.append(("P1a", get(s, SHOW)))
    s = sim([fam([{"age": 35, "employment_income": 19500, "employment_income_tax_paid": 200, "spousal_maintenance_income": 9746.27}], (5,), OX, {"uc_housing_costs_element": 1000.19})])
    out.append(("P1b", get(s, ["universal_credit", "council_tax_reduction_tax_deduction", "council_tax_reduction_applicable_income", "oxford_council_tax_reduction"])))
    for loan in (0, 2600, 6000):
        s = sim([fam([{"age": 35, "employment_income": 19500, L: loan}], (5, 8), OX, {"universal_credit": 7421.58})])
        out.append((f"P1c {loan}", get(s, ["universal_credit", "council_tax_reduction_applicable_income", "oxford_council_tax_reduction"])))
    s = sim([fam([{"age": 35, "employment_income": 26000, L: 6000}], (5, 8), ben={"uc_deduction_rate": 0.1})])
    out.append(("P1d", get(s, SHOW)))
    s = sim([fam([{"age": 35, G: 12990}], (5,), SC)])
    out.append(("P2", get(s, ["universal_credit", "council_tax_reduction_relevant_universal_credit_payments", "council_tax_reduction_working_age_applicable_income", "simulated_council_tax_reduction_benunit"])))
    pytest.fail("\n" + "\n".join(f"{n}: " + ", ".join(f"{k}={np.round(v, 2).tolist()}" for k, v in d.items()) for n, d in out))

NAMES = [*P.RESULTS, "oxford_council_tax_reduction", "is_uc_entitled", "student_income_ends_uc_award", "council_tax_reduction_universal_credit_award", "household_net_income"]

@pytest.mark.parametrize("entered", ["uc_unearned_income", "uc_income_reduction", "universal_credit_pre_benefit_cap", "universal_credit", "uc_benefit_cap_welfare_benefits"])
def test_b_beside_a_family_with_an_entry(entered):
    """Passes only with #3387 laid on: main gives the others the default."""
    other = fam([{"age": 40}], (5,), ben={entered: 1200})
    bad = []
    for place in (LONDON, OX, SC):
        for loan in (6000, 14000):
            f = fam([{"age": 35, "employment_income": 15000, L: loan}], (5, 8), place, {"uc_housing_costs_element": 9000, "uc_deduction_rate": .1})
            alone, both = get(sim([f]), NAMES), get(sim([f, other]), NAMES)
            for n in NAMES:
                if abs(alone[n][0] - both[n][0]) > .01: bad.append((place["region"], loan, n, alone[n][0], both[n][0]))
    assert not bad, bad[:8]

@pytest.mark.parametrize("year", [2012, 2013, 2014, 2016, 2019, 2021, 2022, 2024, 2025, 2029])
def test_c_years(year):
    fams = P.draw_families(year)
    a = P.simulate(P.without_students(fams), year); b = P.simulate(fams, year)
    x, y = get(a, NAMES + ["uc_maximum_amount"], year), get(b, NAMES + ["uc_maximum_amount"], year)
    assert (y["universal_credit"] <= x["universal_credit"] + .011).all()
    assert (y["uc_income_reduction"] >= 0).all() and (y["uc_income_reduction"] <= y["uc_maximum_amount"]).all()
    np.testing.assert_array_equal(x["oxford_council_tax_reduction"], y["oxford_council_tax_reduction"])
    assert (y["simulated_council_tax_reduction_benunit"] <= x["simulated_council_tax_reduction_benunit"] + .011).all(), np.nonzero(y["simulated_council_tax_reduction_benunit"] > x["simulated_council_tax_reduction_benunit"] + .011)
    print(year, (y["universal_credit"] < x["universal_credit"] - 1).sum())

def change(name, formula, base):
    return type(name, (base,), {"formula": formula})

def reforms():
    def neutral(*names):
        class r(Reform):
            def apply(self):
                for n in names: self.neutralize_variable(n)
        return r
    def replace(name, extra):
        class r(Reform):
            def apply(self):
                old = self.get_variable(name)
                f = list(old.formulas.values())[-1]
                def formula(benunit, period, parameters): return f(benunit, period, parameters) + extra
                self.update_variable(type(name, (Variable,), {"value_type": float, "entity": old.entity.__class__ and BenUnit, "definition_period": YEAR, "label": "x", "unit": GBP, "formula": formula}))
        return r
    d = "gov.dwp.universal_credit.means_test."
    return {
        "neutral student": neutral("uc_student_income"),
        "neutral unearned": neutral("uc_unearned_income"),
        "neutral reduction": neutral("uc_income_reduction"),
        "unearned + 600": replace("uc_unearned_income", 600),
        "reduction + 600": replace("uc_income_reduction", 600),
        "disregard 0": {d + "student_income_disregard": {"2026-01-01.2026-12-31": 0}},
        "disregard 1e6": {d + "student_income_disregard": {"2026-01-01.2026-12-31": 1e6}},
        "taper 0.2": {d + "reduction_rate": {"2026-01-01.2026-12-31": .2}},
    }

@pytest.mark.parametrize("name", list(reforms()))
def test_d_reforms(name):
    r = reforms()[name]
    fams = P.draw_families(7)
    kw = P.simulate(fams, Y); 
    x = get(sim(P.without_students(fams), Y, r), NAMES + ["uc_maximum_amount"])
    y = get(sim(fams, Y, r), NAMES + ["uc_maximum_amount"])
    if name in ("neutral student", "neutral unearned", "neutral reduction", "unearned + 600", "disregard 1e6"):
        skip = {"council_tax_reduction_applicable_income", "council_tax_reduction_working_age_applicable_income", "simulated_council_tax_reduction_benunit", "household_net_income"} if name not in ("neutral student", "disregard 1e6") else set()
        for n in NAMES:
            if n not in skip: np.testing.assert_array_equal(x[n], y[n], err_msg=n)
    assert (y["universal_credit"] <= x["universal_credit"] + .011).all()
    assert (y["uc_income_reduction"] >= 0).all()
    np.testing.assert_array_equal(x["oxford_council_tax_reduction"], y["oxford_council_tax_reduction"])

def test_e_odd_inputs():
    cases = [{L: -500}, {L: -500, G: 2600}, {L: 6000, N: 0}, {L: 6000, N: -1}, {L: 6000, N: 12}, {L: 6000, N: 13}, {L: 6000, N: 20}, {G: 990}, {G: 990.01}, {G: 989.99}, {L: 1e6}]
    y = get(sim([fam([{"age": 35, "employment_income": 15000, **c}], (5, 8), SC) for c in cases]), ["uc_unearned_income", "uc_student_income_reduction", "universal_credit", "simulated_council_tax_reduction_benunit", "student_income_ends_uc_award"])
    pytest.fail("\n" + "\n".join(f"{c}: " + str([round(float(v[i]), 3) for v in y.values()]) for i, c in enumerate(cases)))

def test_f_pennies():
    """Whole-penny loans on the edge of using up the award, in every number of periods, against exact pence."""
    rng = np.random.default_rng(3); fams = []
    pays = np.round(rng.uniform(9000, 27000, 60), 2)
    base = get(sim([fam([{"age": 35, "employment_income": float(p)}], (5, 8)) for p in pays]), ["universal_credit_pre_benefit_cap"])["universal_credit_pre_benefit_cap"]
    rows = []
    for p, a in zip(pays, base):
        n = int(rng.integers(1, 13))
        for d in (-.02, -.01, 0, .01, .02):
            loan = round(round(a, 2) / 12 * n + 110 * n + d, 2)
            fams.append(fam([{"age": 35, "employment_income": float(p), L: loan, N: n}], (5, 8))); rows.append((a, n, loan))
    y = get(sim(fams), ["universal_credit_pre_benefit_cap", "is_uc_entitled", "student_income_ends_uc_award"])
    exp = np.array([sum(max(0, a / 12 - (max(0, l / n - 110) if k < n else 0)) for k in range(12)) for a, n, l in rows])
    np.testing.assert_allclose(y["universal_credit_pre_benefit_cap"], exp, atol=.006)
    twelve = np.array([n == 12 for _, n, _ in rows]); assert twelve.any()
    assert (y["is_uc_entitled"][~twelve] == 1).all()
    assert not (y["is_uc_entitled"].astype(bool) & y["student_income_ends_uc_award"].astype(bool)).any()

def test_g_bigger_loans_never_raise_council_tax_reduction():
    places = [SC, {"country": "WALES", "region": "WALES"}, *({**LONDON, "local_authority": a} for a in ("MERTON", "NEWHAM", "WESTMINSTER", "KINGSTON_UPON_THAMES"))]
    rng = np.random.default_rng(11); fams = []
    for i in range(90):
        fams.append(fam([{"age": int(rng.integers(26, 60)), "employment_income": float(rng.choice([0, 9000.33, 16000, 24000]))}] , list(rng.integers(0, 15, rng.integers(0, 4)).tolist()), places[i % 6], {"uc_housing_costs_element": float(rng.choice([0, 5000, 20000])), "uc_deduction_rate": float(rng.choice([0, .15]))}))
    prev = None; falls = 0
    for loan in (0, 1500, 4000, 9000, 14000, 30000):
        for f in fams: f["people"][0][L] = loan
        y = get(sim(fams), ["simulated_council_tax_reduction_benunit", "universal_credit", "household_net_income"])
        if prev is not None:
            for n in y: assert (y[n] <= prev[n] + .02).all(), (loan, n, [(fams[i]["household"], prev[n][i], y[n][i]) for i in np.nonzero(y[n] > prev[n] + .02)[0][:4]])
            falls += (y["simulated_council_tax_reduction_benunit"] < prev["simulated_council_tax_reduction_benunit"] - 1).sum()
        prev = y
    assert falls > 30

def test_h_scotland_against_a_reference():
    rng = np.random.default_rng(5); fams = []
    for i in range(80):
        fams.append(fam([{"age": int(rng.integers(26, 60)), "employment_income": float(rng.choice([0, 0, 8000, 20000])), L: float(rng.choice([3000, 9000.37, 13000])), N: int(rng.integers(1, 13))}], rng.integers(0, 15, rng.integers(1, 4)).tolist(), SC, {"uc_housing_costs_element": float(rng.choice([0, 6000, 20000])), "uc_deduction_rate": float(rng.choice([0, .25]))}))
    names = ["uc_child_element", "uc_childcare_element", "uc_disabled_child_element" , "universal_credit_pre_benefit_cap", "uc_benefit_cap", "uc_benefit_cap_welfare_benefits", "forgoes_universal_credit_for_tax_free_childcare", "council_tax_reduction_relevant_universal_credit_payments"]
    known = []
    x_sim, y_sim = sim(P.without_students(fams)), sim(fams)
    for n in names:
        try: x_sim.calculate(n, Y); known.append(n)
        except Exception as e: print("no", n)
    x, y = get(x_sim, known), get(y_sim, known)
    bad = []; low = 0
    for i, f in enumerate(fams):
        p = f["people"][0]; tot = 0; el = (x["uc_child_element"][i] + x["uc_childcare_element"][i]) / 12
        a = x["universal_credit_pre_benefit_cap"][i] / 12; other = x["uc_benefit_cap_welfare_benefits"][i] / 12 - a
        for k in range(12):
            aw = max(0, a - (max(0, p[L] / p[N] - 110) if k < p[N] else 0))
            aw -= min(aw, max(0, other + aw - x["uc_benefit_cap"][i] / 12 - x["uc_childcare_element"][i] / 12))
            tot += min(el, aw)
        got = y["council_tax_reduction_relevant_universal_credit_payments"][i]
        low += tot < el * 12 - 1
        if abs(got - tot) > .02 and not y["forgoes_universal_credit_for_tax_free_childcare"][i]: bad.append((i, f, got, tot))
    assert not bad, (len(bad), bad[:2])
    assert low > 10

def test_i_non_dependant_student():
    def home(place, loan):
        s = situation([fam([{"age": 45, "employment_income": 14000}], (5,), place)])
        s["people"]["son"] = {"age": {Y: 28}, L: {Y: loan}, N: {Y: 12}}
        s["benunits"]["son"] = {"members": ["son"], "would_claim_uc": {Y: True}, "claims_all_entitled_benefits": {Y: True}, "uc_housing_costs_element": {Y: 0}, "uc_deduction_rate": {Y: 0}}
        s["households"]["h0"]["members"].append("son")
        return get(Simulation(situation=s), ["universal_credit", "simulated_council_tax_reduction_benunit", "oxford_council_tax_reduction"])
    out = []
    for place in (OX, SC, {"country": "WALES", "region": "WALES"}, {**LONDON, "local_authority": "MERTON"}):
        for loan in (0, 6000, 30000): out.append(f"{place.get('local_authority', place['region'])} {loan}: {({k: np.round(v, 2).tolist() for k, v in home(place, loan).items()})}")
    pytest.fail("\n" + "\n".join(out))

@pytest.mark.parametrize("entered,value", [("uc_maximum_amount", 9000), ("uc_earned_income", 1000), ("uc_student_income_reduction", 700), ("uc_benefit_cap", 8000), ("uc_benefit_cap_reduction", 300), ("uc_deductions", 50), ("benefit_cap_welfare_benefits", 30000)])
def test_j_other_entries(entered, value):
    out = []
    for loan in (0, 2600, 14000):
        f = fam([{"age": 35, "employment_income": 15000, L: loan}], (5, 8), SC, {"uc_deduction_rate": .1, entered: value})
        y = get(sim([f]), SHOW + ["council_tax_reduction_relevant_universal_credit_payments", "simulated_council_tax_reduction_benunit"])
        out.append(f"{entered} loan {loan}: " + str({k: round(float(v[0]), 2) for k, v in y.items()}))
        assert 0 <= y["universal_credit"][0] <= y["universal_credit_pre_benefit_cap"][0] + .01
    pytest.fail("\n" + "\n".join(out))

def test_k_entered_student_income():
    f = [fam([{"age": 35, "employment_income": 19500, "uc_student_income": 1610}], (5, 8), OX), fam([{"age": 35, "employment_income": 19500, G: 2600}], (5, 8), OX)]
    y = get(sim(f), SHOW + ["oxford_council_tax_reduction"])
    for k, v in y.items(): 
        if k != "uc_unearned_income": assert abs(v[0] - v[1]) < .01, (k, v)
