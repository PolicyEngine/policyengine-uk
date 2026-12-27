"""Throwaway: fingerprints of the payment, to compare two commits."""

import hashlib
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent))
from zz_own_sums import build, draw, law, nations, score

PAY = "low_earners_pension_payment"


@pytest.mark.parametrize("seed", range(1, 5))
def test_fingerprint(seed):
    out = []
    for year in range(2024, 2031):
        homes = draw(year, 2_000, seed=seed)
        sim = build(year, homes)
        pay = np.asarray(sim.calculate(PAY, year), dtype=np.float32)
        net = np.asarray(sim.calculate("household_net_income", year), dtype=np.float32)
        want, f = law(sim, year, nations(homes))
        far, over = score(pay.astype(float), want)
        mark = lambda v: hashlib.sha256(v.tobytes()).hexdigest()[:12]
        out.append(
            f"FP {seed} {year} n {len(pay)} paid {(pay > 0).sum()} total {pay.astype(float).sum():.2f} pay {mark(pay)} net {mark(net)} further {far.sum()} above {(over > 0.03).sum()}"
        )
    pytest.fail("\n".join(out), pytrace=False)
