import json, sys
OUT = ("maintenance_loan", "maintenance_loan_household_income", "travel_grant", "parents_learning_allowance", "childcare_grant", "maintenance_loan_living_arrangement")
def run(todo):
    import policyengine_uk
    from policyengine_uk import Simulation
    old = "maintenance_loan_self_supported" not in Simulation(situation=dict(people=dict(a=dict(age={2025: 30})))).tax_benefit_system.variables
    WATCH = ("maintenance_loan_living_arrangement", "maintenance_loan_sponsor_income", "maintenance_loan_household_income", "is_claimant_or_partner", "maintenance_loan", "is_household_head", "maintenance_loan_self_supported", "rent_paid_as_lodger")
    G = {}
    for i, h in enumerate(todo):
        k = (h["year"], bool(h.get("tenure")), h.get("married") is not None, tuple(w for w in WATCH if any(w in p for u in h["units"] for p in u)), h.get("alone"))
        G.setdefault(k, []).append(i)
    res = [None] * len(todo)
    for (y, *_), idx in G.items():
        people, bus, hh, at = {}, {}, {}, {}
        for i in idx:
            h = todo[i]; names = []
            for a, u in enumerate(h["units"]):
                g = [f"p{i}_{a}_{b}" for b in range(len(u))]
                for n, p in zip(g, u): people[n] = {k: {y: v} for k, v in p.items() if k[0] != "_" and not (old and k == "maintenance_loan_self_supported")}; at[n] = len(at)
                bus[f"b{i}_{a}"] = dict(members=g, would_claim_uc={y: False}, would_claim_tfc={y: False}, **({"is_married": {y: h["married"][a]}} if h.get("married") is not None else {})); names += g
            hh[f"h{i}"] = dict(members=names, region={y: h.get("region", "NORTH_WEST")}, **({"tenure_type": {y: h["tenure"]}} if h.get("tenure") else {}))
        sim = Simulation(situation=dict(people=people, benunits=bus, households=hh))
        V = {v: sim.calculate(v, y) for v in OUT}
        V["maintenance_loan_living_arrangement"] = [str(getattr(x, "name", x)) for x in (V[OUT[5]].decode() if hasattr(V[OUT[5]], "decode") else V[OUT[5]])]
        for i in idx:
            f = [n for n in people if n.startswith(f"p{i}_")] if len(idx) < 50 else None
            n0 = at[f"p{i}_0_0"]; j = n0 + todo[i]["s"]
            res[i] = [round(float(V[v][j]), 2) for v in OUT[:5]] + [V[OUT[5]][j][:4]]
    return dict(where=policyengine_uk.__file__, res=res)
if __name__ == "__main__": json.dump(run(json.load(open(sys.argv[1]))), open(sys.argv[2], "w"))
