"""Marriage Allowance when a reform changes the £10 it is rounded up to.

The transferable amount is 10% of the personal allowance, rounded up to a
multiple of £10 (ITA 2007 s. 55B(4)(b) and (5)). An increment of nil or less
means no rounding. The amount for 2015-16 is fixed at £1,060 (s. 55B(4)(a)), so
no increment moves it.

By hand for 2026-27: £30,000 of pay less the £12,570 allowance is £17,430, taxed
£3,486 at 20%, and the partner transfers £1,257 before rounding.
"""

import pytest

from policyengine_uk import Simulation

INCREMENT = "gov.hmrc.income_tax.allowances.marriage_allowance.rounding_increment"
CPS_RATE = "gov.contrib.cps.marriage_tax_reforms.expanded_ma.ma_rate"


def simulate(year, changes):
    """A married couple with one earner, and a single person with equal pay."""
    adult = {"age": {year: 35}, "would_claim_marriage_allowance": {year: True}}
    pay = {"employment_income": {year: 30_000}}
    return Simulation(
        situation={
            "people": {"earner": adult | pay, "partner": adult, "single": adult | pay},
            "benunits": {
                "couple": {
                    "members": ["earner", "partner"],
                    "is_married": {year: True},
                },
                "one": {"members": ["single"]},
            },
            "households": {
                "couple": {"members": ["earner", "partner"]},
                "one": {"members": ["single"]},
            },
        },
        reform={
            path: {"2015-01-01.2030-12-31": value} for path, value in changes.items()
        },
    )


@pytest.mark.parametrize(
    "increment, transferred, tax",
    [
        (0, 1_257, 3_234.60),
        (-10, 1_257, 3_234.60),
        (1, 1_257, 3_234.60),
        (10, 1_260, 3_234),
        (1_000, 2_000, 3_086),
        (100_000, 100_000, 0),
    ],
)
def test_each_increment(increment, transferred, tax):
    simulation = simulate(2026, {INCREMENT: increment})
    amount = simulation.calculate("marriage_allowance_transferable_amount", 2026)
    assert amount.tolist() == pytest.approx([transferred] * 3, abs=0.01)
    # A partner cannot give up more than the £12,570 allowance.
    if transferred <= 12_570:
        assert simulation.calculate("income_tax", 2026).tolist() == pytest.approx(
            [tax, 0, 3_486], abs=0.01
        )


@pytest.mark.parametrize("increment", [0, 10, 1_000])
def test_the_fixed_amount_of_2015_16(increment):
    # 30,000 - 10,600 = 19,400, taxed 3,880, less 1,060 x 20% = 212.
    simulation = simulate(2015, {INCREMENT: increment})
    assert simulation.calculate("income_tax", 2015).tolist() == pytest.approx(
        [3_668, 0, 3_880], abs=0.01
    )


def test_the_cps_expanded_allowance_without_rounding():
    # 25% of 12,570 is 3,142.50, worth 628.50.
    simulation = simulate(2026, {CPS_RATE: 0.25, INCREMENT: 0})
    assert simulation.calculate("income_tax", 2026).tolist() == pytest.approx(
        [2_857.50, 0, 3_486], abs=0.01
    )
