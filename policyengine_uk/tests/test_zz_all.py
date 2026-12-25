import numpy as np, pytest
from policyengine_core.periods import YEAR
from policyengine_uk import Microsimulation
from policyengine_uk.data.input_dataframe import DATA_YEAR_KEY
from policyengine_uk.tests.test_state_pension_computed_export import *
pytestmark = [pytest.mark.usefixtures("cloned_uk_tax_benefit_system"), pytest.mark.filterwarnings("ignore")]

@pytest.mark.parametrize("export", EXPORTS)
@pytest.mark.parametrize("reform", [None, AdditionalFromTheYearBefore])
@pytest.mark.parametrize("first", [(ADDON, 2024), (BASIC, 2026), ("household_net_income", 2024), ("carers_allowance", 2025)])
def test_every_variable(export, reform, first):
    sim = native_simulation(mixed=True, reform=reform)
    for y in (2024, 2025, 2026):
        sim.set_input("carers_allowance_pre_overlap", y, [9000, 9000])
        sim.set_input("carer_support_payment_pre_overlap", y, [9000, 9000]) if "carer_support_payment_pre_overlap" in sim.tax_benefit_system.variables else None
    values(sim, *first)
    frame = export(sim)
    frame.attrs[DATA_YEAR_KEY] = 2024
    back = Microsimulation(dataset=frame, reform=reform)
    bad = []; n = 0
    for y in (2024, 2025, 2026, 2027):
        for name, v in sim.tax_benefit_system.variables.items():
            if v.definition_period != YEAR: continue
            try: a = np.asarray(sim.calculate(name, y))
            except Exception as e: a = type(e).__name__
            try: b = np.asarray(back.calculate(name, y))
            except Exception as e: b = type(e).__name__
            n += 1
            same = a == b if isinstance(a, str) or isinstance(b, str) else (np.allclose(a, b, atol=.011, rtol=1e-6, equal_nan=True) if a.dtype.kind in "fiu" else (a == b).all())
            if not same: bad.append((name, y, str(a)[:40], str(b)[:40]))
    print("compared", n, "overlap", values(sim, OVERLAPS[0]), values(sim, "carers_allowance"))
    assert not bad, (len(bad), bad[:12])
