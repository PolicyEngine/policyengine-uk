import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent))
from zz_own_sums import build, law

PAY = "low_earners_pension_payment"


def test_case():
    a = dict(
        employment_income=48926.97,
        employee_pension_contributions=38790.46,
        personal_pension_contributions=13321.6,
        savings_interest_income=1311.55,
    )
    b = dict(
        employment_income=40756.0,
        employee_pension_contributions=26631.19,
        dividend_income=16119.53,
        gift_aid=2502.87,
    )
    out = []
    w = lambda pay, n, **k: dict(
        employment_income=pay, employee_pension_contributions=n, **k
    )
    for label, home in {
        "found": [a, b],
        "round": [
            w(
                49_000,
                38_800,
                personal_pension_contributions=13_000,
                savings_interest_income=1_400,
            ),
            w(30_000, 0),
        ],
        "no interest": [
            w(49_000, 38_800, personal_pension_contributions=13_000),
            w(30_000, 0),
        ],
        "no personal": [w(49_000, 38_800, savings_interest_income=1_400), w(30_000, 0)],
        "MA 1260 no spouse": [w(13_800, 600, marriage_allowance=1_260)],
        "MA couple": [w(9_000, 0), w(13_800, 600)],
        "zero tax": [w(12_000, 600, income_tax_pre_charges=0)],
    }.items():
        sim = build(2025, [("LONDON", home)])
        nat = np.array(["LONDON"] * len(home))
        want, f = law(sim, 2025, nat)
        show = lambda n: np.round(
            np.asarray(sim.calculate(n, 2025), dtype=float), 2
        ).tolist()
        out.append(
            f"CASE {label}: pays {show(PAY)} own sums {want.tolist()} elects {show('makes_marriage_allowance_election')} tax {show('income_tax')}"
        )
    pytest.fail("\n".join(out), pytrace=False)
