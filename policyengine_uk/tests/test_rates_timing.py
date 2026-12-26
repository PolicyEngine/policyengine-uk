"""NI rates in the April to March rating year."""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_domestic_rates_reliefs_properties import (
    on_universal_credit,
)


def bills(inputs, year=2025):
    return Simulation(situation=inputs).calculate("domestic_rates_payable", year)


@pytest.mark.parametrize("year", range(2000, 2018))
def test_before_uc(year):
    inputs = on_universal_credit(year, [dict(ages=[75]), dict(ages=[35])])
    for unit in inputs["benunits"].values():
        unit["council_tax_benefit"] = {year: 0}
    np.testing.assert_equal(bills(inputs, year), [960 if year >= 2008 else 1200, 1200])


def test_birthday():
    # SR 2008/124 regs 3(5), 8. £2 a day from the birthday, inclusive.
    inputs = on_universal_credit(
        2025, [dict(ages=[age], bill=3650) for age in (70, 70, 70, 69, 69, 70, 71)]
    )
    for i, date in enumerate([19550401, 19550402, 19551006, 19560331, 19560401]):
        inputs["people"][f"p{i}_0"]["date_of_birth"] = {2025: date}
    inputs["people"]["p5_0"]["months_since_last_birthday"] = {2025: 0}
    np.testing.assert_allclose(
        bills(inputs), [2920, 2922, 3296, 3648, 3650, 3650, 2920], atol=0.01
    )


@pytest.mark.parametrize("explicit", [False, True])
def test_adult_roles(explicit):
    inputs = on_universal_credit(
        2025,
        [
            dict(ages=[35, 55], earnings=47410, bill=2400),
            dict(ages=[35, 55], earnings=52081, bill=2112, adapted=True),
        ],
    )
    if explicit:
        for person in inputs["people"].values():
            person["is_claimant_or_partner"] = {2025: True}
    # Both partners' pay counts under SR 2016/216 regs 23 and 38.
    np.testing.assert_equal(bills(inputs), [2400, 1584 if explicit else 2112])


@pytest.mark.parametrize(
    "share,expected", [(None, 2400), (0, 2400), (0.25, 1800), (1, 0)]
)
def test_shared_liability(share, expected):
    inputs = on_universal_credit(
        2025, [dict(ages=[45], bill=2400), dict(ages=[35], uc=False)]
    )
    homes = inputs["households"]
    homes["h0"]["members"] = homes["h0"]["members"] + homes.pop("h1")["members"]
    if share is not None:
        inputs["benunits"]["b0"]["share_of_domestic_rates"] = {2025: share}
    assert bills(inputs)[0] == expected


def test_claims():
    inputs = on_universal_credit(
        2025, [dict(ages=[age], bill=1800) for age in (35, 75, 35, 75)]
    )
    inputs["benunits"]["b0"]["would_claim_universal_credit_rate_relief"] = {2025: False}
    inputs["households"]["h1"]["would_claim_lone_pensioner_allowance"] = {2025: False}
    np.testing.assert_equal(bills(inputs), [1800, 1800, 0, 1440])


def test_pay_at_claim():
    # £700 twice then £100 ten times. SR 2017/184 reg 10 freezes
    # monthly excess at £700 * (1 - .55), not £2,400 * .45 / 12.
    inputs = on_universal_credit(2025, [dict(ages=[35], earnings=2400, bill=600)] * 2)
    inputs["benunits"]["b0"]["rate_relief_assessed_excess"] = {2025: 315}
    np.testing.assert_allclose(bills(inputs), [567, 162], atol=0.01)


def test_tax_without_historical_benefit_inputs():
    from policyengine_uk.variables.gov.gov_tax import GOV_TAX_VARIABLES

    years = range(2000, 2018)
    inputs = on_universal_credit(2000, [dict(ages=[35])])
    for entities in inputs.values():
        for entity in entities.values():
            for field, values in entity.items():
                if field != "members":
                    entity[field] = {year: values[2000] for year in years}
    simulation = Simulation(situation=inputs)
    for year in years:
        for name in GOV_TAX_VARIABLES:
            if name != "domestic_rates_payable":
                simulation.set_input(name, year, np.array([0.0]))
        assert simulation.calculate("gov_tax", year)[0] == 1200
