import random
from collections import Counter
import numpy as np
import pytest
from policyengine_uk.tests.throwaway_split_tool import *


@pytest.mark.parametrize("nation, year", CASES)
def test_draw(nation, year):
    count, total, less, more = Counter(), 0, 0, 0
    for named in (False, True):
        for part in range(2):
            rng = random.Random(f"{nation}{year}{named}{part}again")
            homes = [draw_home(rng, named, True) for _ in range(2000)]
            sim, flat = simulate(nation, year, homes)
            new, old = (np.asarray(sim.calculate(k, year), float) for k in (PREMIUM, OLD))
            single = sim.tax_benefit_system.parameters(f"{year}-06-01").gov.dwp.disability_premia.severe_single * 52
            pensioner = np.asarray(sim.calculate("council_tax_reduction_pensioner", year))
            couple = np.asarray(sim.calculate("is_couple", year))
            person = answers(sim, year, flat, homes)
            fell = set()
            for b, (h, u) in enumerate(flat):
                units = homes[h][0]
                if not (pensioner[b] and couple[b]):
                    assert new[b] == old[b]
                    continue
                total += 1
                rates, why = expect(nation, year, units, u, lambda v, j: person[h, v, j], named)
                want = old[b] if rates is None else rates * single
                assert abs(new[b] - want) < 0.02, (named, units, u, new[b], old[b], rates, why)
                if new[b] < old[b] - 0.02:
                    less += 1
                    fell.add(h)
                    count[f"{old[b] / single:.0f}->{new[b] / single:.0f} {why[0]}"] += 1
                more += new[b] > old[b] + 0.02
            if part == 0:
                after = np.asarray(sim.calculate("council_tax_reduction", year), float)
                sim2, _ = simulate(nation, year, homes, **{PREMIUM: old})
                before = np.asarray(sim2.calculate("council_tax_reduction", year), float)
                k = np.array([h for h, _ in flat]) if len(after) == len(flat) else np.arange(len(after))
                down = {int(h) for h in k[after < before - 0.02]}
                assert down <= fell, sorted(down - fell)[:5]
                count["reduction fell"] += len(down)
                count["reduction rose"] += int((after > before + 0.02).sum())
    raise AssertionError(f"@@ {nation} {year} couples {total} less {less} more {more} {dict(count)}")
