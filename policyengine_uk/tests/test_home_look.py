"""A throwaway look at a few households. Each test fails with its figures."""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_high_value_council_tax_surcharge_additional_home import (
    HOUSE_PRICES,
    from_dataset,
    from_situation,
)

S = "high_value_council_tax_surcharge"


@pytest.mark.parametrize("build", [from_situation, from_dataset])
def test_report_path(build):
    n = 8
    sim = build(
        {
            "region": ["LONDON"] * n,
            "tenure_type": ["RENT_PRIVATELY"] * n,
            "additional_home_value": [2e6, 2.5e6, 3.5e6, 5e6, 1999999.99, 2499999.99, 3499999.99, 4999999.99],
            "additional_home_country": ["ENGLAND"] * n,
        },
        reform={HOUSE_PRICES: {"2032-01-01.2032-12-31": 1.40, "2033-01-01.2033-12-31": 1.43}},
    )
    raise AssertionError(build.__name__ + str([round(float(x), 2) for x in sim.calculate(S, 2033)]))


def test_mixed_homes():
    def home(i, **h):
        return {"members": [f"p{i}"], **{k: {2028: v} for k, v in h.items()}}

    D = "gov.hmrc.council_tax.high_value_surcharge.deferral.deduct_from_tax"
    hs = [
        home(0, region="LONDON", tenure_type="OWNED_OUTRIGHT", main_residence_value=2_300_000, additional_home_value=3_200_000, additional_home_country="ENGLAND"),
        home(1, region="LONDON", tenure_type="OWNED_OUTRIGHT", main_residence_value=2_300_000),
        home(2, region="WALES", tenure_type="OWNED_OUTRIGHT", main_residence_value=9_000_000, additional_home_value=9_000_000, additional_home_country="ENGLAND"),
        home(3, region="LONDON", tenure_type="OWNED_OUTRIGHT", main_residence_value=0, additional_home_value=-5, additional_home_country="ENGLAND"),
        home(4, region="LONDON", tenure_type="OWNED_OUTRIGHT", main_residence_value=900_000, additional_home_value=3_200_000, additional_home_country="ENGLAND"),
        home(5, region="LONDON", tenure_type="OWNED_OUTRIGHT", main_residence_value=900_000, additional_home_value=3_200_000, additional_home_country="WALES"),
    ]
    s = {
        "people": {f"p{i}": {"age": {2028: 60}} for i in range(6)},
        "benunits": {f"b{i}": {"members": [f"p{i}"]} for i in range(6)},
        "households": {f"h{i}": h for i, h in enumerate(hs)},
    }
    sim = Simulation(situation=s, reform={D: True})
    names = [S + "_liability", S + "_additional_home", S + "_deferral_eligible", S + "_deferred", S]
    raise AssertionError(str({n[32:]: sim.calculate(n, 2028).tolist() for n in names}))
