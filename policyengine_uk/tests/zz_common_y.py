import numpy as np
from policyengine_core.reforms import Reform
from policyengine_uk import Simulation

NAMES = ["care_to_learn","childcare_grant","childcare_grant_eligible","adult_index_cg",
 "makes_marriage_allowance_election","winter_fuel_payment_eligible","pawhp_eligible"]
try:
    import importlib
    OLD = [getattr(importlib.import_module("policyengine_uk.tests.zz_old." + n), n) for n in NAMES]
except ImportError:
    OLD = None

class Old(Reform):
    def apply(self):
        for v in OLD:
            self.update_variable(v)

class PA(Reform):
    def apply(self):
        self.parameters.gov.hmrc.income_tax.allowances.personal_allowance.amount.update(period="year:2010:40", value=15000)

class OldPA(Reform):
    def apply(self):
        PA.apply(self); Old.apply(self)

def order_of(home, o):
    """home = (region, [family, ...]); family = [person dict, ...]. o=1 reverses everything."""
    region, fams = home
    return region, ([list(f) for f in fams] if o == 0 else [list(f)[::-1] for f in fams][::-1])

def build(homes, year, orders=(0, 1)):
    sit = {"people": {}, "benunits": {}, "households": {}}
    index = []
    for h, home in enumerate(homes):
        for o in orders:
            region, fams = order_of(home, o)
            names = []
            for f, fam in enumerate(fams):
                ns = []
                for i, p in enumerate(fam):
                    n = f"p{h}_{o}_{f}_{i}"
                    sit["people"][n] = {k: {year: v} for k, v in p.items() if not k.startswith("_")}
                    index.append((h, o, p["_id"])); ns.append(n)
                sit["benunits"][f"b{h}_{o}_{f}"] = {"members": ns}
                names += ns
            sit["households"][f"h{h}_{o}"] = {"members": names, "region": {year: region}}
    return sit, index

def run(homes, year, variables, reform=None, orders=(0, 1)):
    """{variable: array homes x orders x persons id (person) or total (else)}"""
    sit, index = build(homes, year, orders)
    sim = Simulation(situation=sit, **({"reform": reform} if reform else {}))
    out = {}
    for v in variables:
        ent = sim.tax_benefit_system.variables[v].entity.key
        a = np.asarray(sim.calculate(v, year), dtype=float)
        if ent != "person":
            a = a[sim.populations[ent].members_entity_id]
        d = {}
        for (h, o, i), x in zip(index, a.tolist()):
            d[(h, o, i)] = round(x, 2)
        out[v] = d
    return out
