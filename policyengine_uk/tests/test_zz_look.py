import numpy as np
from policyengine_uk.tests.test_high_value_council_tax_surcharge_additional_home import from_dataset
from policyengine_uk import Microsimulation, Simulation


def test_scottish_threshold_after_2032(monkeypatch):
    import policyengine_uk.tests.test_high_value_council_tax_surcharge_additional_home as m

    values = [999_999.99, 1_000_000.0, 1_000_000.01, 2_000_000.0]
    m.VALUES = values
    sim = from_dataset(
        {"region": ["SCOTLAND"] * 4, "tenure_type": ["OWNED_OUTRIGHT"] * 4, "main_residence_value": values},
        {"gov.contrib.scotland.high_value_council_tax.in_effect": {"2028-04-01.2040-12-31": True}},
    )
    assert False, str([(y, [round(float(x), 2) for x in np.asarray(sim.calculate("scottish_high_value_council_tax", y))]) for y in range(2031, 2036)])
