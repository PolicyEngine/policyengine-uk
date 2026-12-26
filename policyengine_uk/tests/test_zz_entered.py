import json
import numpy as np
import pytest
from policyengine_uk import Simulation
from policyengine_uk.tests.zz_homes import homes, situation
from policyengine_uk.tests.zz_law import PAYMENTS


@pytest.mark.parametrize("seed", [21, 22])
def test_entered(seed):
    drawn = homes(600, seed)
    for _, units, _ in drawn:
        units[next(iter(units))].setdefault("universal_credit", 1_200)
    here = Simulation(situation=situation(drawn))
    of = lambda n: np.asarray(here.calculate(n, 2021))
    allowance = 12.0 * of("is_uc_work_allowance_eligible") * np.where(of("uc_housing_costs_element") > 0, 293, 515)
    reduction = np.minimum(of("uc_maximum_amount"), np.float32(0.63) * np.maximum(0, of("uc_earned_income_before_work_allowance") - allowance) + of("uc_unearned_income"))
    names = [n for _, u, _ in drawn for n in u]
    before = Simulation(situation=situation(drawn, extra={n: {"uc_income_reduction": reduction[i].item()} for i, n in enumerate(names)}))
    out = []
    for v in [*PAYMENTS, "household_net_income"]:
        a, b = [np.asarray(s.calculate(v, 2021, map_to="household"), float) for s in (before, here)]
        moved = np.flatnonzero(np.abs(a - b) > .005)
        out.append(f"{v} {len(moved)} " + " ".join(f"{i}:{a[i]:.0f}>{b[i]:.0f}" for i in moved[:9]))
        if v == "household_net_income":
            for i in moved[:12]:
                out.append(f"{i} " + json.dumps(drawn[i][1])[:200] + " pre " + str([(round(float(x), 2), round(float(y), 2)) for x, y in zip(np.asarray(before.calculate("universal_credit_pre_benefit_cap", 2021)), of("universal_credit_pre_benefit_cap"))][sum(len(d[1]) for d in drawn[:i]):sum(len(d[1]) for d in drawn[:i + 1])]))
    raise AssertionError("\n".join(out))
