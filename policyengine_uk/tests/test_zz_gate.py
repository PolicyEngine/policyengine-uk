"""Throwaway: who passes each gate for nothing."""
import sys
from pathlib import Path
import numpy as np
import pytest
sys.path.insert(0, str(Path(__file__).parent))
from test_zz_memory import YEAR, population


def test_gate():
    from policyengine_uk import Microsimulation
    from policyengine_uk.data.dataset_schema import UKSingleYearDataset

    person, benunit, household = population(40_000)
    sim = Microsimulation(dataset=UKSingleYearDataset(person=person, benunit=benunit, household=household, fiscal_year=YEAR))
    v = lambda n: np.asarray(sim.calculate(n, YEAR), dtype=float)
    pay, paid_in = v("low_earners_pension_payment"), v("employee_pension_contributions")
    f = next(iter(sim.tax_benefit_system.variables["low_earners_pension_payment"].formulas.values()))
    scope = getattr(f, "__func__", f).__globals__
    people = sim.populations["person"]
    from policyengine_core.periods import period
    p = period(YEAR)
    red = np.asarray(scope["tax_reductions"](people, p, scope["EXCLUDED_REDUCTIONS"]))
    left = np.asarray(scope["tax_after_reductions"](people, p))
    ma = v("marriage_allowance_tax_reduction")
    N = scope["employee_pension_relief"](people, p, sim.tax_benefit_system.parameters)
    rate, low, high = scope["relief_at_source_rules"](people, p, sim.tax_benefit_system.parameters)
    c = N > 0
    a = c & (v("earned_taxable_income") <= low)
    b = c & (red > 0)
    d = c & (v("pension_contributions_relief") > N)
    e = c & (v("marriage_allowance_relinquished") > 0)
    m = b & (red - ma <= 0.005) & (left > 0.01)
    big = v("net_income") > high
    any_ = a | b | d | e
    tight = a | (b & ~m) | ((d | e) & big)
    home = v("person_household_id").astype(int)
    size = lambda mask: np.isin(home, home[mask]).sum()
    out = [f"contributors {c.sum()} paid {(pay > 0).sum()}"]
    for name, x in dict(low=a, reductions=b, at_source=d, gave=e, any=any_, spare_ma=m, tight=tight).items():
        out.append(f"{name}: {x.sum()} people in homes {size(x)} paid {(x & (pay > 0)).sum()} only here {(x & ~((a if name != 'low' else b) | (b if name != 'reductions' else a) | (d if name != 'at_source' else a) | (e if name != 'gave' else a))).sum()}")
    out.append(f"paid outside tight {((pay > 0) & ~tight).sum()}")
    pytest.fail("\n".join(out), pytrace=False)
