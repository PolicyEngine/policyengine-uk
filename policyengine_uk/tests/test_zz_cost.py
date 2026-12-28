"""Throwaway: what formulas run, how often and in which branches, on made-up homes."""
import base64, collections, json, resource, sys, time, weakref, zlib
import numpy as np
import pytest
from policyengine_uk import Simulation

Y = 2025
JOBS = [("none", "few", 1500, False), ("none", "few", 50, True), ("none", "all", 50, True), ("pa", "all", 1, True)]
REFORMS = {
    "pa": {"gov.hmrc.income_tax.allowances.personal_allowance.amount": {f"{Y}-01-01.{Y}-12-31": 9000}},
    "sp": {"gov.contrib.cec.state_pension_increase": -0.1},
    "none": None,
}
W, T, G, RAS = "employment_income", "self_employment_income", "gift_aid", "personal_pension_contributions"
CG = "capital_gains_before_response"
RENT = lambda r, c: dict(property_income=r, property_rental_income=r, property_finance_costs=c)
HOMES = [
    ("LONDON", [([{"age": 60, "esa_income_reported": 5000, "pip_dl_category": "ENHANCED", G: 300}, {"age": 71, "state_pension_reported": 6000, G: 200}], True, False),
                ([{"age": 34, T: 9000, G: 2000, CG: 9000}, {"age": 33, W: 9000, G: 500, RAS: 400, **RENT(2400, 900)}, {"age": 0}, {"age": 6}], True, True)]),
    ("SCOTLAND", [([{"age": 41, T: 11000, G: 1500, RAS: 600, **RENT(3000, 1500)}, {"age": 40, "care_hours": 40, "carers_allowance_reported": 4000}, {"age": 9}], True, True),
                  ([{"age": 73, "state_pension_reported": 9000, T: 2500, G: 900}, {"age": 64, W: 6000, CG: 15000}], True, False),
                  ([{"age": 22, W: 8000, G: 100}], False, True)]),
    ("NORTHERN_IRELAND", [([{"age": 45, W: 52000, CG: 30000, G: 100}, {"age": 44, T: -2000, G: 1000}, {"age": 18, "current_education": "UPPER_SECONDARY"}], True, True),
                          ([{"age": 79, "state_pension_reported": 7000, "savings_interest_income": 3000, G: 4000}], False, False)]),
    ("WALES", [([{"age": 50, W: 13000, T: 1500, G: 6000, CG: 4000}, {"age": 49, G: 50, **RENT(1500, 700)}], True, True),
               ([{"age": 28, T: 12570, G: 1000}, {"age": 2}], False, True), ([{"age": 67, "state_pension_reported": 8000, W: 3000, G: 700}], False, False)]),
]


def build(reform, donors, count):
    P, B, H, i = {}, {}, {}, 0
    keys = {k for _, us in HOMES for u, _, _ in us for d in u for k in d}
    blank = {k: 0 for k in keys} | {"pip_dl_category": "NONE", "current_education": "NOT_IN_EDUCATION"}
    for h, (region, units) in enumerate(HOMES):
        mem = []
        for n, (unit, married, uc) in enumerate(units):
            ids = []
            for d in unit:
                P[f"p{i}"] = {k: {Y: v} for k, v in (blank | d).items()}; ids.append(f"p{i}"); i += 1
            B[f"b{h}_{n}"] = dict(members=ids, is_married={Y: married}, would_claim_uc={Y: uc})
            mem += ids
        H[f"h{h}"] = dict(members=mem, region={Y: region}, rent={Y: 9000}, council_tax={Y: 1500}, tenure_type={Y: "RENT_PRIVATELY"})
    sit = dict(people=P, benunits=B, households=H)
    if donors == "all":
        sit["axes"] = [[dict(name="savings_interest_income", period=Y, index=0, min=0, max=900, count=count)]]
    else:
        for p in P.values(): p[G] = {Y: 0}
        sit["axes"] = [[dict(name=G, period=Y, index=1, min=0, max=3000, count=count)]]
    return Simulation(situation=sit, reform=REFORMS[reform])


def path(sim):
    names = []
    while sim is not None:
        names.append(sim.branch_name); sim = getattr(sim, "parent_branch", None)
    return "/".join(reversed(names))


def watch(monkeypatch):
    runs = collections.defaultdict(lambda: [0, 0, 0])  # (path, variable) -> runs, own ns, people
    made = collections.defaultdict(lambda: [0, 0, 0])  # path -> branches, ns, people
    charge, inside, alive, snap = [], [], [], {"bytes": 0}
    real, new = Simulation._run_formula, Simulation._new_branch

    def _run_formula(self, variable, population, period):
        t = time.perf_counter_ns(); inside.append(0)
        if variable.name == "gift_aid_charge":
            before = sum(r[0] for r in runs.values())
            stack = [f["name"] for f in self.tracer.stack]
        try:
            return real(self, variable, population, period)
        finally:
            d = time.perf_counter_ns() - t; own = d - inside.pop()
            if inside: inside[-1] += d
            r = runs[path(self), variable.name]; r[0] += 1; r[1] += own; r[2] = population.count
            if variable.name == "gift_aid_charge":
                charge.append([path(self), self.populations["person"].count, d // 10**6, sum(r[0] for r in runs.values()) - before, "<".join(stack[-2:-9:-1]), len(stack)])

    def _new_branch(self, name, **k):
        t = time.perf_counter_ns(); b = new(self, name, **k)
        m = made[path(b)]; m[0] += 1; m[1] += time.perf_counter_ns() - t; m[2] = b.populations["person"].count
        alive.append(weakref.ref(b))
        if len(alive) % 15 == 0:
            held, n = collections.Counter(), collections.Counter()
            for w in alive:
                s = w()
                if s is None: continue
                for p in s.populations.values():
                    for h in p._holders.values():
                        st = h._memory_storage
                        for key, a in st._arrays.items():
                            if key not in st._shared: held[path(s)] += getattr(a, "nbytes", 0); n[path(s)] += 1
            total = sum(held.values())
            if total > snap["bytes"]: snap.update(bytes=total, at=len(alive), alive=sum(w() is not None for w in alive), by=[(p, b, n[p]) for p, b in held.most_common(25)])
        return b

    monkeypatch.setattr(Simulation, "_run_formula", _run_formula)
    monkeypatch.setattr(Simulation, "_new_branch", _new_branch)
    return runs, made, charge, snap


@pytest.mark.parametrize("r,donors,count,counting", JOBS)
def test_cost(r, donors, count, counting, monkeypatch):
    sys.setrecursionlimit(5000)
    sim = build(r, donors, count); n = sim.populations["person"].count
    if counting: runs, made, charge, snap = watch(monkeypatch)
    t1 = time.time()
    try: v = np.asarray(sim.calculate("gov_balance", Y)); code = f"{v.sum():.2f}"
    except BaseException as e: code = type(e).__name__ + str(e)[:200]
    line = f"BIG|{r}|{donors}|{n}|{code}|run {time.time() - t1:.1f}s|peak {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024} MB"
    if counting:
        data = dict(runs=[[*k, *v] for k, v in runs.items()], made=[[k, *v] for k, v in made.items()], charge=charge, snap=snap)
        line += f"|formulas {sum(r[0] for r in runs.values())}|branches {sum(m[0] for m in made.values())}|DATA " + base64.b64encode(zlib.compress(json.dumps(data).encode(), 9)).decode()
    pytest.fail(line, pytrace=False)
