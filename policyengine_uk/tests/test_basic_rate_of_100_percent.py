"""Income Tax under a reform that sets the UK basic rate to 100% or near it.

Gift Aid grosses a gift up at the basic rate (ITA 2007 s. 415): the grossed up
amount is what leaves the gift after tax at that rate (s. 998(1)). At 100% no
amount does, so a gift has none, and no gift stays nil.

Every amount below is worked by hand from the personal allowance (£12,570 in
2026-27), the basic rate limit (£37,700) and the 40% higher rate.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.utils.gift_aid import grossed_up_gift

BASIC_RATE = "gov.hmrc.income_tax.rates.uk[0].rate"
REGIONS = ("LONDON", "WALES", "NORTHERN_IRELAND", "SCOTLAND")


def simulate(people, year, rate=None, couple=False):
    """One household for each person, or one for them all if ``couple``."""
    situation = {
        "people": {
            name: {"age": {year: 35}}
            | {k: {year: v} for k, v in inputs.items() if k != "region"}
            for name, inputs in people.items()
        }
    }
    groups = {"home": list(people)} if couple else {name: [name] for name in people}
    situation["benunits"] = {
        f"family {name}": {"members": members, "is_married": {year: couple}}
        for name, members in groups.items()
    }
    situation["households"] = {
        f"household {name}": {
            "members": members,
            "region": {year: people[members[0]].get("region", "LONDON")},
        }
        for name, members in groups.items()
    }
    reform = None if rate is None else {BASIC_RATE: {"2015-01-01.2030-12-31": rate}}
    return Simulation(situation=situation, reform=reform)


def test_no_gift_leaves_the_tax_finite_in_every_nation():
    people = {
        region: {"employment_income": 30_000, "region": region} for region in REGIONS
    }
    reformed = simulate(people, 2026, 1)
    current = simulate(people, 2026)
    tax = reformed.calculate("income_tax", 2026)
    # 30,000 - 12,570 = 17,430, all within the basic rate band.
    np.testing.assert_allclose(tax[:3], 17_430, atol=0.01)
    # The UK rates do not apply to a Scottish taxpayer's pay.
    assert tax[3] == current.calculate("income_tax", 2026)[3]
    assert reformed.calculate("gift_aid_grossed_up", 2026).tolist() == [0] * 4
    # At the 20% rate the tax is 3,486, so each of the three loses 13,944.
    loss = current.calculate("household_net_income", 2026) - reformed.calculate(
        "household_net_income", 2026
    )
    np.testing.assert_allclose(loss, [13_944, 13_944, 13_944, 0], atol=0.01)


@pytest.mark.parametrize(
    "year, tax",
    # Personal allowances of 10,600, 12,500 and 12,570.
    [(2015, 19_400), (2020, 17_500), (2027, 17_430)],
)
def test_no_gift_leaves_the_tax_finite_in_other_years(year, tax):
    simulation = simulate({"adult": {"employment_income": 30_000}}, year, 1)
    assert simulation.calculate("income_tax", year)[0] == pytest.approx(tax, abs=0.01)


@pytest.mark.parametrize(
    "rate, gross, tax",
    [
        # 37,700 + 800 at 0%, and the other 8,930 at 40%.
        (0, 800, 3_572),
        # 37,700 + 1,000 at 20%, and the other 8,730 at 40%.
        (0.2, 1_000, 11_232),
        # ITA 2007 s. 424 brings £46,955.70 up to 99% of the gross gift.
        (0.99, 80_000, 79_200),
        # No grossed up amount: 37,700 at 100%, and the other 9,730 at 40%.
        (1, 0, 41_592),
        # The same at 120%.
        (1.2, 0, 49_132),
    ],
)
def test_a_gift_at_each_basic_rate(rate, gross, tax):
    people = {
        "donor": {"employment_income": 60_000, "gift_aid": 800},
        "other": {"employment_income": 30_000},
    }
    simulation = simulate(people, 2026, rate)
    grossed_up = simulation.calculate("gift_aid_grossed_up", 2026)
    np.testing.assert_allclose(grossed_up, [gross, 0], atol=0.01)
    np.testing.assert_allclose(
        simulation.calculate("income_tax", 2026), [tax, 17_430 * rate], atol=0.01
    )


@pytest.mark.parametrize("pay, gift, tax", [(30_000, 0, 16_170), (50_270, 40, 36_440)])
def test_a_couple_with_marriage_allowance(pay, gift, tax):
    # The £1,260 transferred takes 1,260 x 100% off 17,430, and off 37,700 for
    # pay that sits exactly on the basic rate limit.
    people = {
        "earner": {
            "employment_income": pay,
            "gift_aid": gift,
            "would_claim_marriage_allowance": True,
        },
        "partner": {"would_claim_marriage_allowance": True},
    }
    simulation = simulate(people, 2026, 1, couple=True)
    np.testing.assert_allclose(
        simulation.calculate("income_tax", 2026), [tax, 0], atol=0.01
    )


@pytest.mark.parametrize(
    "rate, income",
    [
        # £30,000 less the grossed up gift: 800 / 0.8 = 1,000 and 800 / 0.5 = 1,600.
        (0.2, 29_000),
        (0.5, 28_400),
        # 800 / 0.01 = 80,000 is more than the income, which stops at nil.
        (0.99, 0),
        # No grossed up amount, so nothing comes off.
        (1, 30_000),
        (1.2, 30_000),
    ],
)
def test_a_gift_in_tax_credit_income_at_each_basic_rate(rate, income):
    people = {
        "donor": {"employment_income": 30_000, "gift_aid": 800},
        "other": {"employment_income": 30_000},
    }
    simulation = simulate(people, 2024, rate)
    with np.errstate(divide="raise", invalid="raise"):
        result = simulation.calculate("tax_credits_current_year_income", 2024)
    np.testing.assert_allclose(result, [income, 30_000], atol=0.01)


def test_a_rate_below_100_percent_divides_as_before():
    gifts = np.array([0, 12.34, 800], dtype=np.float32)
    for rate in (0, 0.2, 0.45, 0.99):
        gross = grossed_up_gift(gifts, rate)
        assert gross.dtype == gifts.dtype
        assert gross.tolist() == (gifts / (1 - rate)).tolist()
