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

NAMES = [*P.RESULTS, "oxford_council_tax_reduction", "is_uc_entitled", "student_income_ends_uc_award", "council_tax_reduction_universal_credit_award", "household_net_income"]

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
            if n in ("uc_deductions", "universal_credit", "council_tax_reduction_applicable_income", "simulated_council_tax_reduction_benunit", "household_net_income") or (n == "uc_unearned_income" and name in ("neutral reduction", "unearned + 600")): continue
            if name == "unearned + 600": continue
            if n not in skip: np.testing.assert_array_equal(x[n], y[n], err_msg=n)
    # A family whose award only the reform creates repays no debts (uc_award_carries_deductions), so compare before debts there.
    created = np.array(sim(fams, Y, r).calculate("uc_award_carries_deductions", Y), dtype=float) == 0
    higher = y["universal_credit"] > x["universal_credit"] + .011
    assert not (higher & ~created).any(), (higher.nonzero(), created.nonzero())
    assert (y["universal_credit"] <= x["universal_credit"] + x["uc_deductions"] + .011).all()
    assert (y["uc_income_reduction"] >= 0).all()
    np.testing.assert_array_equal(x["oxford_council_tax_reduction"], y["oxford_council_tax_reduction"])

def test_i_non_dependant_student():
    def home(place, loan):
        s = situation([fam([{"age": 45, "employment_income": 14000}], (5,), place)])
        s["people"]["son"] = {"age": {Y: 28}, L: {Y: loan}, N: {Y: 12}}
        s["benunits"]["bson"] = {"members": ["son"], "would_claim_uc": {Y: True}, "claims_all_entitled_benefits": {Y: True}, "uc_housing_costs_element": {Y: 0}, "uc_deduction_rate": {Y: 0}}
        s["households"]["h0"]["members"] = [*s["households"]["h0"]["members"], "son"]
        return get(Simulation(situation=s), ["universal_credit", "simulated_council_tax_reduction_benunit", "oxford_council_tax_reduction"])
    out = []
    for place in (OX, SC, {"country": "WALES", "region": "WALES"}, {**LONDON, "local_authority": "MERTON"}):
        for loan in (0, 6000, 30000): out.append(f"{place.get('local_authority', place['region'])} {loan}: {({k: np.round(v, 2).tolist() for k, v in home(place, loan).items()})}")
    pytest.fail("\n" + "\n".join(out))


def test_k_entered_student_income():
    a = get(sim([fam([{"age": 35, "employment_income": 19500, "uc_student_income": 1610}], (5, 8), OX)]), SHOW + ["oxford_council_tax_reduction"])
    b = get(sim([fam([{"age": 35, "employment_income": 19500, G: 2600}], (5, 8), OX)]), SHOW + ["oxford_council_tax_reduction"])
    for k in a: assert abs(a[k][0] - b[k][0]) < .01, (k, a[k], b[k])

def test_l_marginal_rates_and_childcare():
    out = []
    for loan in (0, 2600, 6000, 14000):
        for pay in (14000, 26000):
            f = lambda e: fam([{"age": 35, "employment_income": e, L: loan}], (3, 5), {**LONDON, "local_authority": "MERTON"}, {"uc_deduction_rate": .1})
            s = sim([f(pay)]); m = float(np.array(s.calculate("marginal_tax_rate", Y))[0])
            n = [float(np.array(sim([f(e)]).calculate("household_net_income", Y))[0]) for e in (pay, pay + 1000)]
            c = f(pay); c["people"][1]["childcare_expenses"] = 9000; c["people"][2]["childcare_expenses"] = 3000
            y = get(sim([c]), ["universal_credit", "forgoes_universal_credit_for_tax_free_childcare", "simulated_council_tax_reduction_benunit", "household_net_income"])
            out.append(f"loan {loan} pay {pay}: mtr {m:.3f} by difference {1 - (n[1] - n[0]) / 1000:.3f}; childcare: " + str({k: round(float(v[0]), 2) for k, v in y.items()}))
    pytest.fail("\n" + "\n".join(out))

def test_m_recalculated_after_an_input():
    f = fam([{"age": 35, "employment_income": 26000, L: 0}], (5, 8), OX, {"uc_deduction_rate": .1})
    s = sim([f]); before = get(s, NAMES)
    s.set_input(L, Y, np.array([6000., 0, 0])); 
    for n in list(s.tax_benefit_system.variables):
        if n in NAMES or n.startswith("uc_") or n.startswith("universal_credit"):
            h = s.get_holder(n)
            if (n, "default", __import__("policyengine_core.periods", fromlist=["period"]).period(Y)) not in s._user_input_keys: s.delete_arrays(n)
    y = get(s, ["universal_credit_pre_benefit_cap", "uc_deductions"])
    assert abs(y["universal_credit_pre_benefit_cap"][0] - 1211.9) < .02 and abs(y["uc_deductions"][0] - 127.47) < .02, y

def test_n_couples_two_students_penny_reference():
    fams = P.draw_families(99); a = P.simulate(P.without_students(fams), Y); b = P.simulate(fams, Y)
    names = ["universal_credit_pre_benefit_cap", "universal_credit", "uc_benefit_cap", "uc_benefit_cap_welfare_benefits", "uc_childcare_element", "uc_standard_allowance", "benefit_cap_share_of_year_in_operation", "forgoes_universal_credit_for_tax_free_childcare"]
    x, y = get(a, names), get(b, names); k = (x[names[-1]] == 0) & (y[names[-1]] == 0)
    e = np.array([P.reference_payment(f, x, i) for i, f in enumerate(fams)])
    np.testing.assert_allclose(y[names[0]][k], e[k, 0], atol=.02); np.testing.assert_allclose(y[names[1]][k], e[k, 1], atol=.02)


def near(s, **want):
    got = {k: np.array(s.calculate(k, Y), dtype=float) for k in want}
    for k, v in want.items(): np.testing.assert_allclose(got[k], v, atol=.02, err_msg=str(got))

def test_r_reviewers_households():
    near(sim([fam([{"age": 35, L: 2600, N: 1}], (5, 8), None, {"uc_unearned_income": 0})]), uc_maximum_amount=[12393.36], uc_income_reduction=[0], universal_credit=[12393.36])
    a = {"age": 35, "employment_income": 19500, "employment_income_tax_paid": 200, "spousal_maintenance_income": 9746.27}
    near(sim([fam([a], (5,), OX, {"uc_housing_costs_element": 1000.19})]), universal_credit=[0], council_tax_reduction_tax_deduction=[754.40], council_tax_reduction_applicable_income=[27711.87], oxford_council_tax_reduction=[900])
    for loan in (0, 2600, 6000):
        near(sim([fam([{"age": 35, "employment_income": 19500, L: loan}], (5, 8), OX, {"universal_credit": 7421.58})]), universal_credit=[7421.58], oxford_council_tax_reduction=[1350])
    near(sim([fam([{"age": 35, "employment_income": 26000, L: 6000}], (5, 8), None, {"uc_deduction_rate": .1})]), universal_credit_pre_benefit_cap=[1211.90], uc_deductions=[127.47], universal_credit=[1084.43])
    near(sim([fam([{"age": 35, G: 12990}], (5,), SC)]), universal_credit=[2186.52], council_tax_reduction_relevant_universal_credit_payments=[911.82], council_tax_reduction_working_age_applicable_income=[12911.82], simulated_council_tax_reduction_benunit=[1353.80])

def test_s_later_year_after_an_entry():
    out = []
    for entry in ({}, {"uc_unearned_income": 0}, {"uc_unearned_income": 1200}, {"uc_income_reduction": 0}, {"universal_credit_pre_benefit_cap": 5000}, {"universal_credit": 5000}):
        for loan in (0, 6000):
            s = sim([fam([{"age": 35, "employment_income": 19500, L: loan}], (5, 8), OX, {"uc_deduction_rate": .1, **entry})])
            v = {n: round(float(np.array(s.calculate(n, 2027))[0]), 2) for n in ["uc_maximum_amount", "uc_unearned_income", "uc_income_reduction", "universal_credit_pre_benefit_cap", "uc_deductions", "universal_credit", "oxford_council_tax_reduction"]}
            assert v["uc_income_reduction"] >= 0 and v["universal_credit"] <= v["uc_maximum_amount"], v
            out.append(f"{entry} {loan}: {v}")
    pytest.fail("\n" + "\n".join(out))

def test_t_who_else_loses_or_gains():
    out = []
    names = ["universal_credit", "scottish_child_payment", "forgoes_universal_credit_for_tax_free_childcare", "tax_free_childcare", "simulated_council_tax_reduction_benunit", "household_net_income"]
    show = lambda s: {n: np.round(np.array(s.calculate(n, Y), dtype=float).sum(), 2) for n in names}
    for loan in (0, 6000, 14000, 40000):
        out.append(f"Scotland {loan}: {show(sim([fam([{'age': 35, 'employment_income': 14000, L: loan, N: 12}], (3, 5), SC)]))}")
        c = fam([{"age": 35, "employment_income": 26000, L: loan, N: 12}, {"age": 36, "employment_income": 14000}], (3, 5), {**LONDON, "local_authority": "MERTON"}, {"uc_housing_costs_element": 6000})
        for k in (2, 3): c["people"][k]["childcare_expenses"] = 7000
        out.append(f"childcare {loan}: {show(sim([c]))}")
    pytest.fail("\n" + "\n".join(out))
