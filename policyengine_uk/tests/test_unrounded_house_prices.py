"""Price projections at the first-home cap and the 2026 valuation bands."""

from decimal import Decimal

import numpy as np
import pytest

from policyengine_uk import Simulation


@pytest.mark.parametrize("reverse", [False, True])
def test_first_home_above_relief_cap(reverse):
    members = ["buyer", "partner"]
    if reverse:
        members.reverse()
    sim = Simulation(
        situation={
            "people": {name: {"age": {2024: 40}} for name in [*members, "other"]},
            "households": {
                "first": {
                    "members": members,
                    "region": "LONDON",
                    "main_residence_value": {2024: 487_140.09},
                    "property_purchased": {2025: True},
                    "main_residential_property_purchased_is_first_home": {2025: True},
                },
                "second": {
                    "members": ["other"],
                    "region": "LONDON",
                    "main_residence_value": {2024: 0},
                    "property_purchased": {2025: False},
                    "main_residential_property_purchased_is_first_home": {2025: False},
                },
            },
        }
    )
    # £487,140.09 × 1.0264 = £500,000.588376 exceeds FA 2003 Sch 6ZA's cap.
    # Section 55 Table A gives £125,000 × 2% + £250,000.588376 × 5%.
    np.testing.assert_allclose(
        sim.calculate("stamp_duty_land_tax", 2025), [15_000.03, 0], rtol=0, atol=0.01
    )


def test_home_at_2028_surcharge_threshold():
    # £2m in 2026 prices × 1.0244 × 1.0278 = £2,105,756.64.
    sim = Simulation(
        situation={
            "people": {"owner": {"age": {2028: 40}}},
            "households": {
                "home": {
                    "members": ["owner"],
                    "region": "LONDON",
                    "tenure_type": "OWNED_OUTRIGHT",
                    "main_residence_value": {2028: 2_105_756.64},
                }
            },
        }
    )
    assert sim.calculate("main_residence_value", 2028)[0] == 2_105_756.64
    assert sim.calculate("high_value_council_tax_surcharge", 2028)[0] == 2_500


@pytest.mark.parametrize("year", [2028, 2029, 2032])
def test_surcharge_at_current_price_limits(year):
    # The last listed 2.75% continues in 2032 under the model convention.
    factor = Decimal("1.0244") * Decimal("1.0278") * Decimal("1.0275") ** (year - 2028)
    values = []
    bands = []
    for band, limit in enumerate([2_000_000, 2_500_000, 3_500_000, 5_000_000]):
        boundary = factor * limit
        for pence in range(-40, 41):
            values.append(float(boundary + Decimal(pence) / 100))
            bands.append(band + (pence >= 0))
    sim = Simulation(
        situation={
            "people": {str(i): {"age": {year: 40}} for i in range(len(values))},
            "households": {
                str(i): {
                    "members": [str(i)],
                    "region": "LONDON",
                    "tenure_type": "OWNED_OUTRIGHT",
                    "main_residence_value": {year: value},
                }
                for i, value in enumerate(values)
            },
        }
    )
    np.testing.assert_array_equal(sim.calculate("main_residence_value", year), values)
    scale = sim.tax_benefit_system.parameters(
        str(year)
    ).gov.hmrc.council_tax.high_value_surcharge.amount
    np.testing.assert_allclose(
        sim.calculate("high_value_council_tax_surcharge", year),
        np.array(scale.amounts)[bands],
        rtol=0,
        atol=0.01,
    )
