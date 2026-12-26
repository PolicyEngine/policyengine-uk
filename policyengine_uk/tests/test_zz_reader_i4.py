import numpy as np, pytest
from policyengine_core.data import Dataset
from policyengine_core.reforms import Reform
from policyengine_uk import Simulation, CountryTaxBenefitSystem
S, P = "statutory_maternity_pay", "statutory_paternity_pay"
MA = "maternity_allowance_reported"
KNOWN = CountryTaxBenefitSystem().variables
NEW = S + "_received" in KNOWN
Q, AW, CE, W1, W2, PW = "_qualifying_year", "_average_weekly_earnings", "_continuous_employment", "_earnings_related_weeks", "_later_weeks", "_paid_weeks"

def sim(people, y, **o):
    pp = {}
    for i, d in enumerate(people):
        pp[f"p{i}"] = {k: (v if isinstance(v, dict) else {y: v}) for k, v in d.items() if k in KNOWN}
        pp[f"p{i}"].setdefault("age", {y: 32})
    return Simulation(situation=dict(people=pp, benunits={f"b{i}": {"members": [f"p{i}"]} for i in range(len(people))},
        households={f"h{i}": {"members": [f"p{i}"], "region": {y: "LONDON"}} for i in range(len(people))}), **o)

def got(s, y, who=0):
    r = []
    for v in ((S + "_received", P + "_received") if NEW else (S, P)) + ("maternity_allowance", "employment_benefits"):
        try: r.append(float(np.asarray(s.calculate(v, y), dtype=float)[who]))
        except Exception as e: r.append(type(e).__name__)
    return r

def m(aw, first, later, q=None, **k):
    d = {S + AW: aw, S + CE: True, S + W1: first, S + W2: later, **k}
    if q is not None: d[S + Q] = q
    return d
def f(aw, w, q=None, **k):
    d = {P + AW: aw, P + CE: True, P + PW: w, **k}
    if q is not None: d[P + Q] = q
    return d

# name, people, year read, law for person 0 (all maternity/paternity payments together)
C = []
def c(name, people, y, law, start=None): C.append((name, people if isinstance(people, list) else [people], y, law, start or y))
F26 = 9112.56
# 1. the rows of the table, without and with the entry that settles them
c("both MA 7578.48", m(500, 6, 33, 2026, **{MA: {2025: 7300.02, 2026: 7578.48}}), 2026, F26)
c("both MA then 0", m(500, 6, 33, 2026, **{MA: {2025: 7300.02, 2026: 0}}), 2026, F26)
c("second birth 128.99, no q", m({2025: 128.99}, {2026: 5, 2025: 6}, {2025: 10, 2026: 0}, {2025: 2025}, ), 2026, 0)
c("second birth 128.99, q2026", m({2025: 128.99}, {2026: 5, 2025: 6}, {2025: 10, 2026: 0}, {2025: 2025, 2026: 2026}), 2026, 0)
c("continuing 128.99, q2025", m({2025: 128.99}, {2026: 5, 2025: 1}, {2025: 0, 2026: 0}, {2025: 2025, 2026: 2025}), 2026, 580.5)
c("SPP 128.99 no q", f({2025: 128.99}, {2025: 1, 2026: 1}, {2025: 2025}), 2026, 0)
c("SPP 128.99 q2026", f({2025: 128.99}, {2025: 1, 2026: 1}, {2025: 2025, 2026: 2026}), 2026, 0)
c("SPP 128.99 q2025", f({2025: 128.99}, {2025: 1, 2026: 1}, {2025: 2025, 2026: 2025}), 2026, 116.10)
c("full + 1 wk MA, prior only", m(500, 6, 33, 2026, **{MA: {2025: 187.18}}), 2026, F26 + 194.32)
c("same, both amounts as cash", {S: {2026: F26}, MA: {2025: 187.18, 2026: 194.32}}, 2026, F26 + 194.32)
c("38 wks, prior MA", m(500, 6, 32, 2026, **{MA: {2025: 7300.02}}), 2026, 8918.24)
c("38 wks, prior MA, 0 now", m(500, 6, 32, 2026, **{MA: {2025: 7300.02, 2026: 0}}), 2026, 8918.24)
c("39 wks, prior MA", m(500, 6, 33, 2026, **{MA: {2025: 7300.02}}), 2026, F26)
# 2. early years
for y in range(2004, 2016):
    c(f"{y} no leave", {"employment_income": 12000}, y, 0)
    rate = {2012: 135.45, 2013: 136.78, 2014: 138.18, 2015: 139.58}.get(y)
    c(f"{y} facts", m(500, 6, 33, y), y, 6 * 450 + 33 * rate if rate else np.nan)
    c(f"{y} cash", {S: {y: 4000}}, y, 4000)
# 3. an earlier amount beside this year's facts
for y, r in ((2012, 135.45), (2013, 136.78), (2014, 138.18), (2015, 139.58), (2019, 148.68), (2026, 194.32)):
    pr = {2012: 2050.0, 2013: 2167.2, 2014: 2188.48, 2015: 2210.88, 2019: 2323, 2026: 2994.88}[y]
    c(f"{y} cash {y-1}, 23 later wks, all facts", m(500, 0, 23, y - 1, **{S: {y - 1: pr + 2700}}), y, 23 * r, y - 1)
    c(f"{y} SPP cash {y-1}, 1 wk, all facts", f(500, 1, y - 1, **{P: {y - 1: r}}), y, r, y - 1)
e = m({2025: 500}, {2026: 0}, {2026: 23}, {2026: 2025}, **{S: {2025: 5000}})
c("cash25; facts26, earnings from 25", e, 2026, 23 * 194.32, 2025)
c("same + neighbour enters earnings26", [e, {S + AW: {2026: 400}}], 2026, 23 * 194.32, 2025)
c("same + neighbour's own leave 26", [e, m({2026: 400}, {2026: 6}, {2026: 1}, {2026: 2026}, **{S + CE: {2026: True}})], 2026, 23 * 194.32, 2025)
n = dict(e); n.pop(S + Q); c("cash25; weeks26, no q", n, 2026, 23 * 194.32, 2025)
n = {S: {2025: 5000}, S + W2: {2026: 23}}; c("cash25; weeks26 alone", n, 2026, 23 * 194.32, 2025)
c("cash25; facts26; MA26 971.60", {**e, MA: {2026: 971.60}}, 2026, 23 * 194.32 + 971.6, 2025)
c("cash25; facts26; MA carried", {**e, MA: {2025: 187.18}}, 2026, 23 * 194.32, 2025)
c("cash25; facts26 under limit", {**e, S + AW: {2025: 120}}, 2026, 0, 2025)
g = {P: {2025: 187.18}, **f({2025: 500}, {2026: 1}, {2026: 2025})}
c("SPP cash25; facts26", g, 2026, 194.32, 2025)
c("SPP same + neighbour enters earnings26", [g, {P + AW: {2026: 400}}], 2026, 194.32, 2025)
c("SPP same + neighbour's own leave26", [g, f({2026: 400}, {2026: 2}, {2026: 2026})], 2026, 194.32, 2025)
# 4. what carries
c("q first year only, weeks both", m({2025: 500}, {2025: 6}, {2025: 10, 2026: 23}, {2025: 2025}), 2026, 23 * 194.32, 2025)
c("q both, weeks both", m({2025: 500}, {2025: 6}, {2025: 10, 2026: 23}, {2025: 2025, 2026: 2025}), 2026, 23 * 194.32, 2025)
c("q both, weeks first only", m({2025: 500}, {2025: 6}, {2025: 10}, {2025: 2025, 2026: 2025}), 2026, 0, 2025)
c("facts first only, read year 2", m({2025: 500}, {2025: 6}, {2025: 33}, {2025: 2025}), 2026, 0, 2025)
c("facts first only, read year 3", m({2025: 500}, {2025: 6}, {2025: 33}, {2025: 2025}), 2027, 0, 2025)
c("left the job entered", m({2025: 500}, {2025: 6}, {2025: 10, 2026: 23}, {2025: 2025, 2026: 2025}, **{S + CE: {2025: True, 2026: False}}), 2026, 0, 2025)
c("negative q", m(120, 6, 33, -1), 2026, 0)
c("q 2030 in 2026", m(130, 6, 33, 2030), 2026, 39 * 117)
c("q 1", m(112, 1, 0, 1), 2026, 100.8)
c("neg MA", m(500, 6, 33, 2026, **{MA: {2026: -5}}), 2026, F26)
c("cash now + facts", m(500, 6, 33, 2026, **{S: {2026: 3000}}), 2026, 3000)
c("cash -5 now + facts", m(500, 6, 33, 2026, **{S: {2026: -5}}), 2026, np.nan)
c("cash 0 now + facts", m(500, 6, 33, 2026, **{S: {2025: 5000, 2026: 0}}), 2026, F26, 2025)

def test_table():
    L = []
    for name, people, y, law, start in C:
        try: r = got(sim(people, start), y)
        except Exception as x: r = [type(x).__name__ + str(x)[:60]]
        t = [f"{v:.2f}" if isinstance(v, float) else str(v) for v in r]
        L.append(f"{y}|{name}|{'|'.join(t)}|law {law:.2f}")
    pytest.fail("\n" + "\n".join(" ## ".join(L[i:i + 3]) for i in range(0, len(L), 3)), pytrace=False)

class Core(Dataset):
    def __init__(self, x): self.file_path = None; self.x = x
    def load_dataset(self):
        b = dict(person_id=[1, 2], person_benunit_id=[1, 2], person_household_id=[1, 2], benunit_id=[1, 2], household_id=[1, 2], age=[32, 30], region=["LONDON", "SCOTLAND"],
                 household_weight=[1.0, 1.0], rent=[0.0, 0.0], council_tax=[0.0, 0.0], employment_income=[12000.0, 9000.0], tenure_type=["RENT_PRIVATELY"] * 2)
        d = {k: {"2025": np.array(v)} for k, v in b.items()}
        for k, v in self.x.items():
            if k in KNOWN: d[k] = {str(t): np.array(z) for t, z in v.items()}
        return d

def test_other():
    L = []
    core = {"none": {}, "cash25": {S: {2025: [5000., 0.]}}, "cash25+26": {S: {2025: [5000., 0.], 2026: [0., 3000.]}}, "cash26 only": {S: {2026: [700., 3000.]}},
            "spp26": {P: {2026: [100., 200.]}}, "MA25": {MA: {2025: [7300.02, 0.]}}, "MA25+26": {MA: {2025: [7300.02, 0.], 2026: [0., 500.]}},
            "facts25": {S + AW: {2025: [500., 400.]}, S + CE: {2025: [True, True]}, S + W1: {2025: [6., 0.]}, S + W2: {2025: [33., 0.]}, S + Q: {2025: [2025, 0]}},
            "facts25+26,MA25": {MA: {2025: [7300.02, 0.]}, S + AW: {2025: [500., 400.]}, S + CE: {2025: [True, True]}, S + W1: {2026: [6., 6.]}, S + W2: {2026: [33., 33.]}, S + Q: {2026: [2026, 2026]}}}
    for k, x in core.items():
        try:
            s = Simulation(dataset=Core(x)); o = []
            for y in (2025, 2026, 2027):
                o.append(f"{y}: " + " ".join("/".join(f"{z:.2f}" for z in np.asarray(s.calculate(v, y), dtype=float)) for v in ("employment_benefits", "maternity_allowance", "household_net_income")))
            L.append(f"CORE {k}| " + " | ".join(o))
        except Exception as z: L.append(f"CORE {k}| {type(z).__name__} {str(z)[:150]}")
    s = sim([m(500, 6, 33, 2026), {S: F26}, {"employment_income": F26}, {}], 2026)
    for v in ("uc_gross_employed_earnings", "uc_gross_earned_income", "employer_cost", "ni_class_1_income", "tax_credits_statutory_parental_pay", "gov_spending", "gov_balance", "household_benefits", "hbai_benefits", "uc_individual_earned_income_before_mif", "uc_childcare_treated_as_in_paid_work", "pre_budget_change_household_benefits", "council_tax_reduction_applicable_income", "income_support_applicable_income", "uc_work_related_group"):
        if v in s.tax_benefit_system.variables:
            z = s.calculate(v, 2026); z = z.decode_to_str() if hasattr(z, "decode_to_str") else z
            L.append(f"READER {v}| " + " ".join(str(q) for q in z))
    class Neut(Reform):
        def apply(self): self.neutralize_variable(S)
    class NeutMA(Reform):
        def apply(self): self.neutralize_variable("maternity_allowance")
    for nm, R in (("no SMP", Neut), ("no MA", NeutMA)):
        s = sim([m(500, 6, 33, 2026, **{MA: 7000}), m(500, 6, 33, 2026), {S: 3000}], 2026, reform=R)
        L.append(f"REFORM {nm}| " + " ; ".join(str(got(s, 2026, i)) for i in range(3)))
    pytest.fail("\n" + "\n".join(L), pytrace=False)
