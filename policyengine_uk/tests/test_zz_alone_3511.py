"""Throwaway, not for merging: each made-up home alone, beside the same home among others; and each council's own variable beside the home's."""
import sys
from pathlib import Path
import numpy as np
import pytest
sys.path.insert(0, str(Path(__file__).parent))
import test_zz_last_3511 as T

OUT = ["universal_credit", "uc_deductions", "uc_benefit_cap_reduction", T.CTR, "merton_council_tax_reduction", "newham_council_tax_reduction", "kingston_upon_thames_council_tax_reduction", "westminster_council_tax_reduction", "oxford_council_tax_reduction",
       "council_tax_reduction_non_dep_deductions", "council_tax_reduction_applicable_income", "council_tax_reduction_working_age_applicable_income", "scottish_child_payment", "housing_benefit", "tax_free_childcare"]


@pytest.mark.parametrize("year", [2016, 2019, 2021, 2022, 2024, 2025, 2026, 2030])
def test_alone(year):
    homes = T.draw(year, 44, 21)
    sim = T.build(homes, year)
    together = {v: np.array(sim.calculate(v, year), float) for v in OUT}
    b, sizes, out = T.heads(homes), [len(u) for u, *_ in homes], []
    for h, x in enumerate(homes):
        one = T.build([x], year)
        for v in OUT:
            a = np.array(one.calculate(v, year), float)
            t = together[v][b[h]:b[h] + sizes[h]]
            if len(a) == sizes[h] and np.abs(a - t).max() > 0:
                out.append(f"h{h} {x[1]} {v[:34]} alone {a} together {t}")
    own = sum(together[v] for v in OUT[4:9])
    pens = np.array(sim.calculate("council_tax_reduction_pensioner", year))
    odd = [f"{u}: own {own[u]:.2f} home {together[T.CTR][u]:.2f}" for u in np.where((own > 0) & (np.abs(own - together[T.CTR]) > .01))[0]]
    pytest.fail(f"{year} differ {len(out)} councils-own-differ {len(odd)} pensioners {pens.sum()}\n" + "\n".join(out[:4] + odd[:3]))
