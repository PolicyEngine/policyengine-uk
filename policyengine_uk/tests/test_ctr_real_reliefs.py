"""Pensioner CTR uses the couple's actual reliefs (SI 2012/2885 Sch 1 para 17)."""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_council_tax_reduction_entered_charges import (
    MAIDSTONE,
    PENSION_CHARGE,
    results,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def pension(amount, rent=0, trade=0):
    return {
        "private_pension_income": amount,
        "property_income": rent,
        "self_employment_income": trade,
        # Actual expenses exceed the trading allowance even for a small profit.
        "self_employment_gross_receipts": trade + 1500 if trade else 0,
    }


@pytest.mark.parametrize(
    "region, first, second, claim, expected",
    [
        # Both pensions below £12,570. Neither spouse benefits from a transfer.
        ("WALES", pension(12000, 4000), pension(12280, trade=2400), False, 0.0000),
        ("WALES", pension(12280, 4000), pension(12000, trade=2400), False, 0.0000),
        ("SOUTH_EAST", pension(10500, 6500), pension(12400, trade=3000), False, 0.0000),
        # Higher income £25,000 gets MCA. (19,000 - 12,570) × .2 - 1,170.
        (
            "SOUTH_EAST",
            pension(12000, 10000),
            pension(19000, trade=6000),
            True,
            116.0000,
        ),
        # £300 pension tax + £120 wages + £120 extra charge + £486 spouse tax.
        (
            "SOUTH_EAST",
            {**MAIDSTONE, PENSION_CHARGE: 7360},
            pension(15000),
            False,
            1026.0000,
        ),
        # The election compares savings rounded to pennies. At £289.98 the
        # saving (290 - 289.98) × .2 rounds to nil. A penny below, it rounds
        # to 1p and the donor pays (12,280 - 11,310) × .2 on counted income.
        (
            "SOUTH_EAST",
            pension(12000, 4000),
            pension(12280, trade=289.97),
            False,
            194.0000,
        ),
        (
            "SOUTH_EAST",
            pension(12000, 4000),
            pension(12280, trade=289.99),
            False,
            0.0000,
        ),
    ],
)
def test_real_transfer(region, first, second, claim, expected):
    adults = [{**first, "age": 93 if claim else 72}, second]
    inputs = {"claims_married_couples_allowance": claim}
    deduction, award = results(
        [
            (region, adults, 0, inputs),
            ("SCOTLAND", [pension(13000)], 0, {}),
            (region, adults[::-1], 0, inputs),
        ]
    )
    np.testing.assert_allclose(deduction[::2], expected, rtol=0, atol=0.001)
    if region == "WALES":
        np.testing.assert_allclose(award[::2], 754.8400, rtol=0, atol=0.001)


@pytest.mark.parametrize("year", [2026, 2029, 2031])
@pytest.mark.parametrize("sacrifice", [0, 3000])
def test_reformed_subsets(year, sacrifice, employer_change=False):
    def calculate(types):
        situation = {"people": {}, "benunits": {}, "households": {}}
        for i, retired in enumerate(types):
            name = f"p{i}"
            situation["people"][name] = {
                "age": {year: 75 if retired else 42},
                "private_pension_income": {year: 12000 if retired else 0},
                "employment_income_before_lsr": {year: 8000},
                # Rent tapers the allowance, forcing the comparison beside pay.
                "property_income": {year: 98000 if retired else 0},
                "pension_contributions_via_salary_sacrifice": {year: sacrifice},
            }
            situation["benunits"][f"b{i}"] = {"members": [name]}
            situation["households"][f"h{i}"] = {
                "members": [name],
                "region": {year: "WALES"},
                "council_tax": {year: 2000},
            }
        allowance = "gov.hmrc.income_tax.allowances.personal_allowance.amount"
        reform = {allowance: {"2026-01-01.2100-12-31": 13000}}
        if employer_change:
            rate = "gov.hmrc.national_insurance.class_1.employer_scale[1].rate"
            reform[rate] = {str(year): 0.16}
        sim = Simulation(situation=situation, reform=reform)
        return sim.calculate("council_tax_reduction_tax_deduction", year)

    together = calculate([True, False] * 150)
    for index, retired in enumerate([True, False]):
        np.testing.assert_array_equal(together[index::2], calculate([retired])[0])


def test_salary_sacrifice_with_changed_employer_cost():
    test_reformed_subsets(2031, 3000, employer_change=True)


@pytest.mark.parametrize("entered", [False, True])
def test_wages_do_not_create_a_transfer_in_the_annual_charge(entered):
    # FA 2004 s.227. £30 of taxable wages uses £30 of the £37,700 band.
    # The pension and pay bear £686 + £6. The charge rises by £6 only
    # where removing pay brings £30 back into the basic rate band.
    claims = []
    for excess, charge in [(37500, 7500), (37700, 7546), (38000, 7666)]:
        worker = {
            **pension(12000),
            "employment_income": 600,
            "pension_annual_allowance_chargeable_amount": excess,
        }
        if entered:
            worker[PENSION_CHARGE] = charge
        for adults in ([worker, pension(16000)], [pension(16000), worker]):
            claims.append(("SOUTH_EAST", adults, 0, {}))
    deduction, _ = results(claims)
    np.testing.assert_allclose(
        deduction, np.repeat([692.0000, 698.0000, 698.0000], 2), rtol=0, atol=0.001
    )


@pytest.mark.parametrize(
    "region, first, second, expected",
    [
        # The first spouse receives £252. £3,967 x 19% + £1,383 x 20% - £252 is
        # £778.33, and the donor pays (£14,120 - £11,310) x 19% = £533.90.
        (
            "SCOTLAND",
            {
                "private_pension_income": 13020,
                "employment_income": 4900,
                "savings_interest_income": 600,
            },
            pension(14120),
            1312.2300,
        ),
        # £252 covers the first spouse's £1,200 x 19%. A profit of £2,300 bears
        # notional tax only, here nil.
        (
            "SCOTLAND",
            {
                **pension(13020, trade=2300),
                "employment_income": 750,
                "savings_interest_income": 600,
            },
            pension(14120),
            533.9000,
        ),
        (
            "SCOTLAND",
            {
                **pension(13020, trade=2300),
                "employment_income": 4900,
                "savings_interest_income": 600,
            },
            pension(14120),
            1312.2300,
        ),
        # No transfer: (£765 + £7,828) x 20%.
        (
            "WALES",
            {
                "private_pension_income": 12535,
                "employment_income": 800,
                "dividend_income": 500,
            },
            {"private_pension_income": 19598, "employment_income": 800},
            1718.6000,
        ),
    ],
)
def test_pay_keeps_the_tax_of_both_spouses(region, first, second, expected):
    """Without the pay the couple would make another choice."""
    deduction, _ = results(
        [(region, [first, second], 0, {}), (region, [second, first], 0, {})]
    )
    np.testing.assert_allclose(deduction, expected, rtol=0, atol=0.001)


@pytest.mark.parametrize(
    "share, pay, second_pay, expected, reduction",
    [
        # Nobody transfers. (£11,970 + £4,900 - £12,570) x 20% is £860, and
        # the other spouse pays (£14,070 + £400 - £12,570) x 20% = £380.
        (600, 4900, 400, 1240.0000, 70.8400),
        # £10,570 + £800 is below the allowance. The other pays £1,500 x 20%.
        (2000, 800, 0, 300.0000, 1062.8400),
    ],
)
def test_pension_share_left_out_beside_pay(share, pay, second_pay, expected, reduction):
    # WSI 2013/3029 Sch 1 para 11(13) and Sch 4 para 22.
    first = {
        "private_pension_income": 12570,
        "employment_income": pay,
        "part_2_capital_income": share,
        "part_2_capital_income_in_private_pension": share,
        "part_2_capital_value": 10000,
    }
    second = {"private_pension_income": 14070, "employment_income": second_pay}
    deduction, award = results(
        [("WALES", [first, second], 0, {}), ("WALES", [second, first], 0, {})]
    )
    np.testing.assert_allclose(deduction, expected, rtol=0, atol=0.001)
    np.testing.assert_allclose(award, reduction, rtol=0, atol=0.001)


@pytest.mark.parametrize("entered", [False, True])
def test_annual_charge_that_the_pay_brings_in(entered):
    # FA 2004 s 227. £800 of pay moves £800 of pension saving from the 20% to
    # the 40% band, £160. Nobody transfers: (£3,000 + £800) x 20% is £760, and
    # the other spouse pays (£12,800 - £12,570) x 20% = £46.
    first = {
        "private_pension_income": 15570,
        "employment_income": 800,
        "savings_interest_income": 600,
        "pension_annual_allowance_chargeable_amount": 36200,
    }
    if entered:
        first[PENSION_CHARGE] = 7820
    second = {"private_pension_income": 12000, "employment_income": 800}
    deduction, award = results(
        [("SOUTH_EAST", [first, second], 0, {}), ("SOUTH_EAST", [second, first], 0, {})]
    )
    np.testing.assert_allclose(deduction, 966.0000, rtol=0, atol=0.001)
    np.testing.assert_allclose(award, 450.0400, rtol=0, atol=0.001)


@pytest.mark.parametrize("gift", [0, 718, 719, 720])
def test_gift_aid_that_the_pay_just_covers(gift):
    # ITA 2007 s 423. Nobody transfers. £900 x 20% covers the £180 reclaimed on
    # £720. The couple pay (£900 + £1,380) x 20%.
    first = {
        "private_pension_income": 13070,
        "employment_income": 400,
        "savings_interest_income": 350,
        "gift_aid": gift,
    }
    adults = [first, pension(13950)]
    deduction, _ = results(
        [("SOUTH_EAST", adults, 0, {}), ("SOUTH_EAST", adults[::-1], 0, {})]
    )
    np.testing.assert_allclose(deduction, 456.0000, rtol=0, atol=0.001)


def test_trade_alone_can_prevent_a_transfer():
    # £12,150 + £7,434 leaves no gain from transferring. Only the other
    # pension bears tax, (£20,792 - £12,570) × 20%. No rent is needed.
    adults = [pension(20792), pension(12150, trade=7434)]
    deduction, _ = results([("WALES", adults, 0, {}), ("WALES", adults[::-1], 0, {})])
    np.testing.assert_allclose(deduction, 1644.4000, rtol=0, atol=0.001)
