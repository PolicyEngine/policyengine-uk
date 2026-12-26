"""Throwaway: every benefit and tax in net income whose amount differs between the parts of the year."""
import numpy as np
import pytest
from policyengine_uk.programs import budget_variables
from policyengine_uk.tests.zz_carers import carer_homes
from policyengine_uk.tests.zz_homes import homes, odd_homes
from policyengine_uk.tests.zz_law import LAST, PARTS, results

DRAWS = {"carers": lambda: carer_homes(700, 4), "odd": lambda: odd_homes(900, 81), "plain": lambda: homes(900, 82)}


@pytest.mark.parametrize("draw", DRAWS)
def test_leaves(draw):
    drawn = [h for h in DRAWS[draw]() if not any("universal_credit" in u for u in h[1].values())]
    results(drawn)
    here, states = LAST["here"], LAST["states"]
    out = []
    names = [*budget_variables("benefit"), *budget_variables("tax"), "pension_contributions", "household_market_income"]
    for v in dict.fromkeys(names):
        def of(sim):
            return np.asarray(sim.calculate(v, 2021, map_to="household"), float)
        each = [of(s) for s in states]
        differ = np.ptp(np.array(each), axis=0) > .005
        average = sum(n * e for (_, n), e in zip(PARTS, each)) / 12
        h = of(here)
        if differ.any() or (np.abs(h - average) > .05).any():
            out.append(f"{v}: parts differ {differ.sum()}, here not the average {(np.abs(h - average) > .05).sum()}, same in all parts but not here {((np.abs(h - each[0]) > .05) & ~differ).sum()}")
    raise AssertionError(f"LEAVES {draw} {len(drawn)} homes, {len(set(names))} leaves @@ " + " @@ ".join(out))
