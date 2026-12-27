"""Throwaway: a fingerprint of every yearly variable, to compare two versions."""

import hashlib

import numpy as np
import pytest

from policyengine_uk.tests.zz_homes import build, homes_for

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


@pytest.mark.parametrize("year", [2015, 2018, 2021, 2023, 2025, 2026, 2030])
def test_still(year):
    parts, count, bad = [hashlib.sha256() for _ in range(12)], 0, []
    for kind, n in [("household", 40), ("person", 12), ("family", 12)]:
        sim = build(homes_for(year, kind, n), year)
        names = sorted(sim.tax_benefit_system.variables)
        for name in names:
            v = sim.tax_benefit_system.variables[name]
            if name in ("rent_after_contributed_change", "housing_benefit_eligible_rent_x") or str(v.definition_period) not in ("year", "DateUnit.YEAR"):
                continue
            try:
                x = np.asarray(sim.calculate(name, year))
            except Exception:
                bad.append(name)
                continue
            count += 1
            k = int(hashlib.md5(name.encode()).hexdigest(), 16) % 12
            parts[k].update(name.encode() + str(x.dtype).encode() + (x.tobytes() if x.dtype.kind != "O" else str(list(x)).encode()))
    pytest.fail(f"{year} n={count} bad={len(set(bad))} " + " ".join(p.hexdigest()[:8] for p in parts), pytrace=False)
