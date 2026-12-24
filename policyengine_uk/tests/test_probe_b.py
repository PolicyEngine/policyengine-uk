import importlib.util, pathlib
import numpy as np, pytest
from policyengine_uk import Simulation
from policyengine_uk.model_api import Scenario
Y = 2026
HERE = pathlib.Path(__file__).parent

def old(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

def use_main(simulation):
    simulation.tax_benefit_system.update_variable(old("old_main_sim").simulated_council_tax_reduction_benunit)
    simulation.tax_benefit_system.update_variable(old("old_main_ctb").council_tax_benefit)

NATIONS = [("ENGLAND","MAIDSTONE"),("ENGLAND","MERTON"),("ENGLAND","NEWHAM"),("ENGLAND","OXFORD"),("SCOTLAND","CITY_OF_EDINBURGH"),("WALES","CARDIFF")]

@pytest.mark.parametrize("seed", range(4))
def test_cmp(seed):
    r = np.random.default_rng(seed)
    P, B, HH, meta = {}, {}, {}, []
    for h in range(1200):
        c, la = NATIONS[r.integers(6)] if r.random() < .5 else NATIONS[0]
        n = int(r.integers(2, 4)); ids = []; bill = round(float(r.choice([0, r.uniform(300, 4000)], p=[.03,.97])), 2)
        student = r.random() < .15
        for f in range(n):
            u = []
            old_ = r.random() < .45
            for k in range(int(r.integers(1, 3))):
                pid = f"h{h}f{f}p{k}"; u.append(pid)
                P[pid] = {"age": int(r.integers(68, 90) if old_ else r.integers(25, 60)), "is_household_head": f == 0 and k == 0, "is_claimant_or_partner": True,
                          "council_tax_benefit_reported": round(float(r.choice([0, r.uniform(0, 3000)])), 2) if k == 0 else 0}
                if student and r.random() < .5: P[pid]["in_FE"] = True
            inc = round(float(r.choice([0, r.uniform(5000, 30000), 60000])), 2)
            B[f"h{h}f{f}"] = {"members": u, "liable_for_share_of_household_rent": f > 0, "would_claim_uc": False, "would_claim_pc": False,
                "would_claim_council_tax_reduction": bool(r.random() < .8),
                "council_tax_reduction_applicable_income": inc, "council_tax_reduction_working_age_applicable_income": inc}
            ids += u
        HH[f"h{h}"] = {"members": ids, "country": c, "local_authority": la, "council_tax": bill, "rent": 12000, "tenure_type": "RENT_PRIVATELY",
             "savings": float(r.choice([0, 30000], p=[.85, .15])), "council_tax_band": str(r.choice(list("ABCDEFGH")))}
        meta.append(c)
    sit = {g: {n: {k: v if k == "members" else {Y: v} for k, v in e.items()} for n, e in d.items()} for g, d in (("people", P), ("benunits", B), ("households", HH))}
    new = Simulation(situation=sit)
    main = Simulation(situation=sit, scenario=Scenario(simulation_modifier=use_main))
    q = lambda s, v: np.asarray(s.calculate(v, Y))
    bill = q(new, "council_tax"); a, b = q(new, "council_tax_reduction"), q(main, "council_tax_reduction")
    sims = q(new, "council_tax_reduction_household_has_simulated_claim").astype(bool)
    cl = q(new, "council_tax_reduction_claimant_benunit").astype(bool) & q(new, "council_tax_reduction_scheme_supported").astype(bool)
    hh = np.array([int(k[1:].split("f")[0]) for k in B])
    simnew = q(new, "simulated_council_tax_reduction_benunit")
    nilhome = np.bincount(hh, weights=cl & (simnew == 0), minlength=len(bill)) > 0
    paid = np.bincount(hh, weights=cl * simnew, minlength=len(bill)) > 0
    m = np.array(meta); band = np.array([HH[k]["council_tax_band"] for k in HH])
    sep = (m == "SCOTLAND") & np.isin(band, list("EFGH"))
    out = []
    for c in ("ENGLAND", "SCOTLAND", "WALES"):
        x = m == c
        out.append(f"{c}: homes {x.sum()} simulated {(x&sims).sum()} nil-claim {(x&nilhome).sum()} allnil {(x&sims&~paid).sum()} over bill new {(x&sims&(a>bill+.01)).sum()} main {(x&sims&(b>bill+.01)).sum()} over in unsim homes {(x&~sims&(a>bill+.01)).sum()} "
          f"changed all {(x&(abs(a-b)>.001)).sum()} changed with no nil claim outside sep {(x&~nilhome&~sep&(abs(a-b)>.001)).sum()} changed with a paying claim outside sep {(x&paid&~sep&(abs(a-b)>.001)).sum()} up {(x&(a-b>.001)).sum()} down {(x&(b-a>.001)).sum()} up outside sep {(x&~sep&(a-b>.001)).sum()} maxdiff-noise {np.max(np.where(x&paid&~sep,abs(a-b),0)):.6f}")
    for o in out: print("E  ", o)
    print("E   nonvac", (abs(q(new,"council_tax_benefit")).sum()))
    raise AssertionError(" | ".join(out))
