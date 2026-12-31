import traceback
import numpy as np
from policyengine_uk.tests.test_wtc_claim_history import worker
from policyengine_uk.utils import tax_credit_claims as t


def test_look():
    out = []
    old = t.migration_claim

    def look(benunit, period):
        v = benunit("uc_migration_claim", period)
        sim = benunit.simulation
        h = benunit.get_holder("uc_migration_claim")
        a = h.get_array(period, sim.branch_name)
        out.append(f"{period} branch={sim.branch_name} type={type(v).__name__} dtype={np.asarray(v).dtype} first={np.asarray(v)[:1]!r} stored={type(a).__name__} cached={'uc_migration_claim' in str(list(getattr(sim, '_fast_cache', {}) or {})[:400])}")
        return benunit.filled_array(False)

    t.migration_claim = look
    try:
        sim = worker(True, {2022: True, 2023: True, 2024: False}, 0)
        sim.calculate("working_tax_credit", 2024)
        sim = worker(capital=0)
        sim.set_input("universal_credit", 2024, [1])
        sim.calculate("wtc_report_closed", 2024)
    except Exception:
        out.append(traceback.format_exc()[-1500:])
    finally:
        t.migration_claim = old
    raise AssertionError("\n".join(out))
