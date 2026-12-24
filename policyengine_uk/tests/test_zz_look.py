import numpy as np
from policyengine_uk.tests.test_high_value_council_tax_surcharge_additional_home import from_dataset, house_price_reform


def test_scottish_threshold_after_2032():
    n = 4
    sim = from_dataset(
        {
            "region": ["SCOTLAND"] * n,
            "tenure_type": ["OWNED_OUTRIGHT"] * n,
            "main_residence_value": [999_999.99, 1_000_000.0, 2_000_000.0, 2_000_000.01],
        },
        {**house_price_reform({2032: 1.20, 2033: 1.25}), "gov.contrib.scotland.high_value_council_tax.in_effect": {"2028-04-01.2040-12-31": True}},
    )
    out = {}
    for y in (2028, 2032, 2033):
        for v in ("scottish_high_value_council_tax", "council_tax_band_d_amount", "simulated_council_tax"):
            out[y, v] = np.asarray(sim.calculate(v, y)).tolist()
    assert False, str(out)
