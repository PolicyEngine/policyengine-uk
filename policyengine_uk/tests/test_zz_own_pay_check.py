"""Throwaway check: made-up homes, main's formulas against the repair."""
import hashlib, importlib.util, json, pathlib, random
import numpy as np, pytest
from policyengine_core.reforms import Reform
from policyengine_uk import Simulation

HERE = pathlib.Path(__file__).parent
def load(name):
    spec = importlib.util.spec_from_file_location("zz_" + name, HERE / f"zz_main_{name}.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return getattr(m, "maintenance_loan_" + name)
class Main(Reform):
    def apply(self):
        self.update_variable(load("household_income")); self.update_variable(load("sponsor_income"))

A = "maintenance_loan_household_income"
GR = ["adult_dependants_grant", "parents_learning_allowance", "childcare_grant", "travel_grant"]
V = [A, "maintenance_loan"] + GR
REG = ["NORTH_EAST", "LONDON", "EAST_OF_ENGLAND", "SOUTH_WEST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
WORK = ("employment_income", "employment_expenses", "payroll_giving", "employee_pension_contributions")


def sims(homes, year=2025):
    ppl, bu, hh = {}, {}, {}
    for h, fam in enumerate(homes):
        ms = []
        for n, p in enumerate(fam):
            ppl[f"p{h}_{n}"] = {k: {year: v} for k, v in {**p, "is_household_head": n == 0}.items()}; ms.append(f"p{h}_{n}")
        bu[f"b{h}"] = {"members": ms, "would_claim_uc": {year: False}, "would_claim_tfc": {year: False}}
        hh[f"h{h}"] = {"members": ms, "region": {year: "NORTH_WEST"}}
    sit = {"people": ppl, "benunits": bu, "households": hh}
    return Simulation(situation=sit, reform=Main), Simulation(situation=sit)
S = {"age": 30, "in_HE": True, "childcare_grant_full_time_student": True}
def law(partner, kids, costs):
    """Reg 47 in 2025/26, on the partner's income alone."""
    adg = 0 if partner > 15835.98 else 3545 - max(0, partner - 8746) / 2
    pla = 0 if not kids or partner > 18957.98 else 2024 - max(0, partner - 14910) / 2
    lo, hi, week = (9727, 20107.23, 199.62) if kids == 1 else (11118, 28914.47, 342.24)
    cg = 0 if not kids or partner > hi else min(.85 * costs, week * 52 - max(0, partner - lo))
    return adg, pla, cg
G3 = GR[:3]
def compare(cases):
    homes = []
    for pay, partner, kids, costs, pension in cases:
        me = {**S, "employment_income": pay, "is_parent": kids > 0}
        other = {"age": 32, "is_parent": kids > 0, "private_pension_income" if pension else "employment_income": partner}
        homes.append([me, other] + [{"age": 4, "childcare_expenses": costs / kids} for _ in range(kids)])
    a, b = sims(homes); at = np.cumsum([0] + [len(h) for h in homes])[:-1]
    g = lambda s, v: np.round(np.asarray(s.calculate(v, 2025), dtype=float)[at], 2)
    m, r = np.array([g(a, v) for v in G3]).T, np.array([g(b, v) for v in G3]).T
    return m, r, np.round([law(c[1], c[2], c[3]) for c in cases], 2)

def test_zz_grid():
    cases = [(8000, 8000, 0, 0, 0), (8000, 10000, 0, 0, 0), (8000, 12000, 0, 0, 0), (8000, 12500, 0, 0, 0), (8000, 15000, 0, 0, 0), (0, 15000, 0, 0, 0),
             (8000, 18500, 1, 5000, 0), (8000, 19000, 1, 5000, 1), (0, 19000, 1, 5000, 1)]
    m, r, l = compare(cases)
    show("odd", {str(c): [m[i].tolist(), r[i].tolist(), l[i].tolist()] for i, c in enumerate(cases)})

def test_zz_draws():
    r_ = random.Random(3711)
    cases = [(round(r_.uniform(1000, 15000), 2), round(r_.uniform(0, 30000), 2), r_.choice([0, 0, 1, 2]), round(r_.uniform(500, 12000), 2), r_.random() < .3) for _ in range(1000)]
    m, r, l = compare(cases); out = {}
    for k, v in enumerate(G3):
        mv = np.abs(r[:, k] - m[:, k]) > .005; dm, dr = np.abs(m[:, k] - l[:, k]), np.abs(r[:, k] - l[:, k])
        out[v] = dict(move=int(mv.sum()), closer=int((mv & (dr < dm - .005)).sum()), further=int((mv & (dr > dm + .005)).sum()), exact=int((mv & (dr < .02)).sum()), above_law=float(np.round((r - l)[mv, k].max(), 2)) if mv.any() else 0)
    show("all", out)

def show(tag, out):
    t = json.dumps(out, default=str)
    pytest.fail("\n".join(f"{tag}|" + t[i:i + 360] for i in range(0, len(t), 360)), pytrace=False)
