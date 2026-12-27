"""Throwaway helpers for a comparison, not for merging."""
import re, sys, types
from pathlib import Path
import numpy as np
from policyengine_uk import Simulation
HERE = Path(__file__).parent
HOME, OUT, LON = "LIVING_WITH_PARENTS", "AWAY_OUTSIDE_LONDON", "AWAY_IN_LONDON"
ARR, INC, SELF = "maintenance_loan_living_arrangement", "maintenance_loan_household_income", "maintenance_loan_self_supported"
ADG = "adult_dependants_grant_eligible"
DFE = "policyengine_uk.variables.gov.dfe.maintenance_loans."
SRC = {}
def formulas(ver):
    if ver in SRC: return SRC[ver]
    out = {}
    for short, name in (("arr", ARR), ("inc", INC), ("adg", ADG), ("ccg", "childcare_grant_household_income")):
        if not (HERE / f"zz_{ver}_{short}.txt").exists(): continue
        t = (HERE / f"zz_{ver}_{short}.txt").read_text()
        if short == "arr":
            t = re.sub(r"class MaintenanceLoanLivingArrangement\(Enum\):\n(?:    .*\n|\n(?=    [A-Z]))+", f"from {DFE}maintenance_loan_living_arrangement import MaintenanceLoanLivingArrangement\n", t)
        t = t.replace(f"from {DFE}{INC} import", f"from zz_{ver}_inc import")
        if short in ("inc", "ccg"): t = t.replace(f"from {DFE}{ARR} import", f"from zz_{ver}_arr import")
        m = types.ModuleType(f"zz_{ver}_{short}"); sys.modules[m.__name__] = m
        exec(compile(t, m.__name__, "exec"), m.__dict__)
        out[name] = m.__dict__[name].formula
    SRC[ver] = out
    return out
def patch(sim, ver):
    if ver == "installed": return
    for n, f in formulas(ver).items():
        v = sim.tax_benefit_system.variables[n]
        for k in list(v.formulas): v.formulas[k] = f
def build(homes, year, ver="installed", **kw):
    S = dict(people={}, benunits={}, households={})
    for h, home in enumerate(homes):
        mem = []
        for u, unit in enumerate(home["units"]):
            names = []
            for n, d in unit.items():
                S["people"][f"{h}_{n}"] = {k: {year: v} for k, v in d.items() if not k.startswith("_")}
                names.append(f"{h}_{n}")
            S["benunits"][f"{h}_{u}"] = dict(members=names); mem += names
        S["households"][str(h)] = dict(members=mem, region={year: home.get("region", "NORTH_WEST")})
        if home.get("tenure"): S["households"][str(h)]["tenure_type"] = {year: home["tenure"]}
    known = Simulation(situation=dict(people={"a": {"age": {2024: 30}}})).tax_benefit_system.variables if SELF in str(S) else None
    if known is not None and SELF not in known:
        for d in S["people"].values(): d.pop(SELF, None)
    sim = Simulation(situation=S, **kw); patch(sim, ver)
    return sim, list(S["people"])
OUTS = ("maintenance_loan", "travel_grant", "adult_dependants_grant", "childcare_grant", "parents_learning_allowance")
def results(homes, year, ver, extra=(), **kw):
    sim, names = build(homes, year, ver, **kw)
    r = {v: np.asarray(sim.calculate(v, year), dtype=float) for v in (INC, *OUTS, *extra)}
    r["arr"] = [str(getattr(x, "name", x)) for x in sim.calculate(ARR, year)]
    return r, names, sim
