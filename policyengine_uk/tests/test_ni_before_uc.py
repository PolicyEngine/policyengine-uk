"""New claims before SR 2017/190 arts 4 and 24 took effect."""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_universal_credit_northern_ireland_start_properties import (
    situation,
)


@pytest.mark.parametrize("year", [2015, 2016, 2017])
def test_parent_without_reports(year):
    parent = dict(adults=[30], children=[3], tenure="RENT_FROM_COUNCIL")
    homes = situation(year, [parent, dict(parent, region="LONDON"), parent])
    for home in homes["households"].values():
        home["rent"] = {year: 5_200}
    # Supplying a formula override for just one unit fills the other units
    # with False too. Enter each family's choice in the opt-out simulation.
    sim = Simulation(situation=homes)
    for i, unit in enumerate(homes["benunits"].values()):
        unit["would_claim_IS"] = {year: i != 2}
        unit["would_claim_housing_benefit"] = {year: i != 2}
    choices = Simulation(situation=homes)
    # £73.10 a week and the full council rent. The other parent opts out.
    for name, amount in (("income_support", 73.10 * 52), ("housing_benefit", 5_200)):
        np.testing.assert_allclose(
            sim.calculate(name, year), [amount, 0, amount], rtol=0, atol=0.001
        )
        np.testing.assert_allclose(
            choices.calculate(name, year), [amount, 0, 0], rtol=0, atol=0.001
        )


def test_tenant_capital_limit():
    tenant = dict(adults=[30], tenure="RENT_FROM_COUNCIL")
    homes = situation(2016, [tenant] * 3)
    for i, capital in enumerate([15_999.99, 16_000, 16_000.01]):
        homes["households"][f"h{i}"]["rent"] = {2016: 4_000}
        homes["benunits"][f"b{i}"]["benunit_reported_capital"] = {2016: capital}
    # At the limit £40 weekly tariff income is below the personal allowance.
    np.testing.assert_allclose(
        Simulation(situation=homes).calculate("housing_benefit", 2016),
        [4_000, 4_000, 0],
        rtol=0,
        atol=0.001,
    )


def test_new_income_support_claim_limits():
    # Existing allowance, £1 weekly tariff per £250 or part above £6,000.
    cases = [
        (4, 15.99, 0, 73.10),
        (4, 16, 0, 0),
        (4, 16.01, 0, 0),
        (5, 0, 0, 0),
        (6, 0, 0, 0),
        (3, 0, 5_999.99, 73.10),
        (3, 0, 6_000, 73.10),
        (3, 0, 6_000.01, 72.10),
        (3, 0, 15_999.99, 33.10),
        (3, 0, 16_000, 33.10),
        (3, 0, 16_000.01, 0),
    ]
    homes = situation(
        2016,
        [dict(adults=[30], children=[age], hours=h) for age, h, _, _ in cases],
    )
    for i, (_, _, savings, _) in enumerate(cases):
        homes["households"][f"h{i}"]["savings"] = {2016: savings}
    np.testing.assert_allclose(
        Simulation(situation=homes).calculate("income_support", 2016),
        [weekly * 52 for _, _, _, weekly in cases],
        rtol=0,
        atol=0.001,
    )


def test_carer_can_be_either_partner():
    pairs = [(carer, h) for carer in (0, 1) for h in (23.99, 24, 24.01)]
    homes = situation(2016, [dict(adults=[30, 31])] * len(pairs))
    for i, (carer, hours) in enumerate(pairs):
        for j in (0, 1):
            adult = homes["people"][f"a{i}_{j}"]
            adult["is_carer_for_benefits"] = {2016: j == carer}
            adult["weekly_hours"] = {2016: 0 if j == carer else hours}
    np.testing.assert_array_equal(
        Simulation(situation=homes).calculate("income_support_eligible", 2016),
        [True, False, False] * 2,
    )


def test_universal_credit_reported_or_entered_before_it_started():
    """A report can't be of an award that nobody had, so it changes nothing:
    Jobseeker's Allowance is 73.10 x 52 = 3,801.20. An entered award stands
    and takes the place of the older benefits."""
    homes = situation(2016, [dict(adults=[30])] * 3)
    homes["people"]["a1_0"]["universal_credit_reported"] = {2016: 4_000}
    homes["benunits"]["b2"]["universal_credit"] = {2016: 4_000}
    for i in (0, 1):
        homes["benunits"][f"b{i}"]["universal_credit"] = {2016: 0}
    simulation = Simulation(situation=homes)
    np.testing.assert_allclose(
        simulation.calculate("jsa_income", 2016),
        [3_801.20, 3_801.20, 0],
        rtol=0,
        atol=0.001,
    )
