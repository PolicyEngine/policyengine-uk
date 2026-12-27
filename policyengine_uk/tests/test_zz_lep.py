import numpy as np
import pytest

from policyengine_uk.tests.zz_lep_draw import KEYS, study
from policyengine_uk.tests.zz_lep_law import payment


@pytest.mark.parametrize("seed", [3, 4, 5])
@pytest.mark.parametrize("year", range(2024, 2031))
def test_draw(year, seed):
    homes, sim, f, p, got = study(year, 1_700, seed)
    law = payment(f, p)
    strict = payment(f, p, S_uk=False)
    couple = f["partner_ani"] > -1e8
    payer = f["C"] > 0
    tol = 0.06
    over, under = got > law + tol, got < law - tol
    further = np.abs(got - law) > law + tol
    near = np.abs(got - law) < law - tol
    lines = [
        f"@{year}/{seed} people {len(got)} payers {payer.sum()} couples {(couple & payer).sum()} | nearer {near.sum()} max {(law - np.abs(got - law)).max():.2f}"
        f" FURTHER {further.sum()} max {(np.abs(got - law) - law).max():.2f} over {over.sum()} max {(got - law).max():.2f}"
        f" under {under.sum()} max {(law - got).max():.2f} | strict Scots over {(got > strict + tol).sum()} max {(got - strict).max():.2f} sums {got.sum():.2f} {law.sum():.2f}"
    ]
    for i in np.argsort(-(got - law))[:4]:
        if over[i]:
            lines.append(f"O{i} {f['nation'][i]} got {got[i]:.2f} law {law[i]:.2f} " + " ".join(f"{k}={f[k][i]:g}" for k in KEYS if f[k][i] and k != "partner_ani") + f" pt={f['partner_ani'][i]:.0f}")
    for i in np.argsort(got - law)[:1]:
        if under[i]:
            lines.append(f"U{i} {f['nation'][i]} got {got[i]:.2f} law {law[i]:.2f} " + " ".join(f"{k}={f[k][i]:g}" for k in KEYS if f[k][i] and k != "partner_ani") + f" pt={f['partner_ani'][i]:.0f}")
    raise AssertionError("\n".join(lines))
