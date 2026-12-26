import hashlib
import numpy as np, pandas as pd, pytest
from policyengine_core.data import Dataset
from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.utils.scenario import Scenario

R = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "NORTH_EAST"]
SMP, SPP, MA = "statutory_maternity_pay", "statutory_paternity_pay", "maternity_allowance_reported"
OUT = ["household_net_income", "hbai_household_net_income", "gov_balance", "gov_spending", "household_benefits",
       "income_tax", "national_insurance", "ni_employer", "employment_benefits", "employer_cost", "maternity_allowance",
       "universal_credit", "pension_credit", "housing_benefit", "income_support", "esa_income", "council_tax_reduction",
       "child_benefit", "working_tax_credit", "child_tax_credit", "tax_credits_current_year_income",
       "scottish_child_payment", "best_start_grant", "tax_free_childcare", "student_loan_repayments"]

def build(year, seed, cash_when, n=36, **opt):
    r = np.random.default_rng(seed)
    P, B, H = {}, {}, {}
    U = lambda a: float(np.round(a, 2))
    for h in range(n):
        home = []
        for b in range(1 + (h % 4 == 0)):
            adults = 1 + int(r.random() < .55); kids = int(r.integers(0, 4)); fam = []
            for a in range(adults):
                age = int(r.choice([19, 24, 32, 38, 45, 67, 74], p=[.05, .2, .3, .2, .1, .08, .07]))
                d = {"age": {year: age}, "employment_income": {year: U(r.choice([0, 6000, 9500, 12570, 14000, 25000, 51000, 101000, 130000]) + r.integers(0, 900) * (r.random() < .7))}}
                if r.random() < .15: d["self_employment_income"] = {year: U(r.choice([-4000, -1, 0, 3000, 20000]))}
                if r.random() < .15: d["savings_interest_income"] = {year: U(r.integers(0, 4000))}
                if age > 60: d["state_pension_reported"] = {year: U(r.integers(3000, 11000))}
                for v, p, hi in ((SMP, .35, 9000), (SPP, .3, 500), (MA, .25, 7000)):
                    if r.random() < p:
                        w = {"now": year, "before": year - 1}.get(cash_when) or int(r.choice([year, year - 1]))
                        d[v] = {w: U(r.choice([0, -5, .01, hi * r.random(), hi * r.random(), hi * 1.0]))}
                        if v != MA and r.random() < .4: d[v + "_weeks"] = {w: float(r.choice([-1, 0, 2, 13, 39]))}
                q = f"p{h}_{b}_{a}"; P[q] = d; fam.append(q)
            for k in range(kids):
                q = f"k{h}_{b}_{k}"; P[q] = {"age": {year: int(r.integers(0, 17))}}; fam.append(q)
            uc = bool(r.random() < .6)
            B[f"b{h}_{b}"] = {"members": fam, "would_claim_uc": {year: uc}}
            home += fam
        H[f"h{h}"] = {"members": home, "region": {year: R[h % 5]}, "rent": {year: U(r.choice([0, 5200, 9000]))}, "council_tax": {year: 1400.0},
                      "tenure_type": {year: str(r.choice(["RENT_PRIVATELY", "RENT_FROM_COUNCIL", "OWNED_OUTRIGHT"]))}}
    return Simulation(situation=dict(people=P, benunits=B, households=H), **opt)

def digest(sim, y):
    out, tot = hashlib.md5(), {}
    miss = 0
    for v in OUT:
        if v not in sim.tax_benefit_system.variables: miss += 1; continue
        x = np.round(np.asarray(sim.calculate(v, y), dtype=float), 2) + 0.0
        out.update(x.tobytes()); tot[v] = x.sum()
    return out.hexdigest()[:10], tot, miss

@pytest.mark.parametrize("part", range(4))
def test_draws(part):
    L = []
    for y in range(2015, 2032):
        if y % 4 != part: continue
        c = []
        for i, w in enumerate(("now", "before", "mixed")):
            opt = {}
            if w == "mixed": opt["scenario"] = Scenario(parameter_changes={"gov.hmrc.income_tax.allowances.personal_allowance.amount": {str(y): 9000}})
            try:
                a, t, m = digest(build(y, 77000 + y * 10 + i, w, **opt), y)
                c.append(f"{w}:{a} net={t['household_net_income']:.0f} eb={t['employment_benefits']:.0f} ma={t['maternity_allowance']:.0f} miss{m}")
            except Exception as e:
                c.append(f"{w}:{type(e).__name__} {str(e)[:70]}")
        L.append(f"{y} " + " | ".join(c))
    pytest.fail("\n" + "\n".join(L), pytrace=False)

class Core(Dataset):
    def __init__(self, extra): self.file_path = None; self.extra = extra
    def load_dataset(self):
        base = dict(person_id=[1, 2], person_benunit_id=[1, 2], person_household_id=[1, 2], benunit_id=[1, 2], household_id=[1, 2], age=[32, 30],
                    region=["LONDON", "SCOTLAND"], household_weight=[1.0, 1.0], rent=[0.0, 0.0], council_tax=[0.0, 0.0], employment_income=[12000.0, 9000.0],
                    tenure_type=["RENT_PRIVATELY"] * 2)
        d = {k: {"2025": np.array(v)} for k, v in base.items()}
        for k, v in self.extra.items(): d[k] = {str(t): np.array(x) for t, x in v.items()}
        return d

def show(sim, names, years):
    return " ".join(f"{n[:9]}{str(y)[2:]}=" + ",".join(f"{x:.2f}" for x in np.asarray(sim.calculate(n, y), dtype=float)) for y in years for n in names)

CORE = {"smp25": {SMP: {2025: [5000., 0.]}}, "smp25+26": {SMP: {2025: [5000., 0.], 2026: [0., 3000.]}}, "smp26": {SMP: {2026: [700., 3000.]}},
        "spp25+27": {SPP: {2025: [374.36, 0.], 2027: [100., 200.]}}, "smp+weeks": {SMP: {2025: [5000., 0.], 2026: [1000., 0.]}, SMP + "_weeks": {2025: [20., -1.], 2026: [4., -1.]}},
        "ma25": {MA: {2025: [7300.02, 0.]}}, "ma25+26": {MA: {2025: [7300.02, 0.], 2026: [0., 500.]}}}

def test_core_cash():
    L = []
    for k, e in CORE.items():
        try: L.append(f"CORE {k}: " + show(Simulation(dataset=Core(e)), ["employment_benefits", "maternity_allowance", "household_net_income"], (2025, 2026, 2027)))
        except Exception as x: L.append(f"CORE {k}: {type(x).__name__} {str(x)[:200]}")
    t = {"person_id": [1, 2], "person_benunit_id": [1, 2], "person_household_id": [1, 2], "age": [32, 30], SMP: [5000., 0.], SPP: [0., 300.], MA: [0., 7000.]}
    ds = UKSingleYearDataset(person=pd.DataFrame(t), benunit=pd.DataFrame({"benunit_id": [1, 2]}), household=pd.DataFrame({"household_id": [1, 2], "region": ["LONDON", "WALES"],
         "household_weight": [1., 1.], "council_tax": [0., 0.], "rent": [0., 0.], "tenure_type": ["RENT_PRIVATELY"] * 2}), fiscal_year=2025)
    L.append("SINGLE: " + show(Simulation(dataset=ds), ["employment_benefits", "maternity_allowance", "household_net_income"], (2025, 2026, 2030)))
    # household route: allowance or pay entered for the year before; allowance entered directly
    def one(d, y=2026): return Simulation(situation=dict(people={"a": d}, benunits={"b": {"members": ["a"]}}, households={"h": {"members": ["a"], "region": {2025: "LONDON"}}}))
    for k, d in {"MA25+cashSMP26": {MA: {2025: 7300.02}, SMP: {2026: 9112.56}}, "MA25only": {MA: {2025: 7300.02}}, "maternity_allowance25": {"maternity_allowance": {2025: 7300.02}},
                 "SMP25": {SMP: {2025: 5000}}, "SMP25,SMP26=0": {SMP: {2025: 5000, 2026: 0}}, "MA monthly": {MA: {"month:2026-04:12": 1200}}}.items():
        try: L.append(f"HOME {k}: " + show(one({"age": {2025: 32}, **d}), ["employment_benefits", "maternity_allowance", "household_net_income"], (2025, 2026, 2027)))
        except Exception as x: L.append(f"HOME {k}: {type(x).__name__} {str(x)[:200]}")
    pytest.fail("\n" + "\n".join(L), pytrace=False)
