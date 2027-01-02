"""An entered Step 7 charge counts in pensioner Council Tax Reduction as the
same charge calculated does (#3011).

The schemes deduct the tax payable on the income they count (England SI
2012/2885 Sch 1 para 17(13), Wales WSI 2013/3029 Sch 1 para 11(13), Scotland
SSI 2012/319 reg 31(12)). A charge that pay brings in is tax on that pay. The
rest of the charge is not deducted.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

YEAR = 2026
DEDUCTION = "council_tax_reduction_tax_deduction"
AWARD = "council_tax_reduction"
TAX = "income_tax_before_winter_fuel_payment_charge"
CHARGES = "income_tax_charges"
CHILD_BENEFIT_CHARGE = "CB_HITC"
PENSION_CHARGE = "personal_pension_contributions_tax"
REGIONS = ("SOUTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND")

# Taxable pension: 14,070 - 12,570 = 1,500. Without pay, 1,500 + 36,200 is
# exactly the 37,700 basic rate band, so the charge is 36,200 x 20% = 7,240.
# With 600 of pay, 600 of it moves to 40%: 7,240 + 120 = 7,360.
MAIDSTONE = {
    "private_pension_income": 14_070,
    "employment_income": 600,
    "pension_annual_allowance_chargeable_amount": 36_200,
}
# Child Benefit of 1,406.60. Without pay (70,000 - 60,000) / 200 = 50% of
# 1,406 is 703. With it (75,000 - 60,000) / 200 = 75% is 1,054.
CHILD_BENEFIT = {"private_pension_income": 70_000, "employment_income": 5_000}


def simulate(claims):
    """Each claim is (region, adults, children, benefit unit inputs)."""
    situation = {"people": {}, "benunits": {}, "households": {}}
    for i, (region, adults, children, benunit) in enumerate(claims):
        names = [f"adult{i}_{n}" for n in range(len(adults))]
        for name, inputs in zip(names, adults):
            situation["people"][name] = {"age": 72, **inputs}
        for n in range(children):
            names.append(f"child{i}_{n}")
            situation["people"][names[-1]] = {"age": 8}
        situation["benunits"][f"benunit{i}"] = {
            "members": names,
            "is_married": len(adults) == 2,
            "would_claim_uc": False,
            "would_claim_child_benefit": True,
            **benunit,
        }
        situation["households"][f"household{i}"] = {
            "members": names,
            "region": region,
            "council_tax": 2_000,
        }
        if region == "SOUTH_EAST":
            situation["households"][f"household{i}"]["local_authority"] = "MAIDSTONE"
    for group in situation.values():
        for entity in group.values():
            for name, value in entity.items():
                if name != "members":
                    entity[name] = {YEAR: value}
    return Simulation(situation=situation)


def results(claims):
    simulation = simulate(claims)
    return [
        np.asarray(simulation.calculate(variable, YEAR), dtype=float)
        for variable in (DEDUCTION, AWARD)
    ]


@pytest.mark.parametrize("entered", [None, CHARGES, PENSION_CHARGE])
def test_the_annual_allowance_charge_of_a_maidstone_pensioner(entered):
    """With the tax entered as 7,540, main also deducts 300 in each case: the
    7,540 less the 7,240 due without pay. The award is 2,000 - 20% x
    (14,670 - 5 a week - 300 - 13,312) = 1,840.40, as on main."""
    adult = {**MAIDSTONE, TAX: 7_540}
    if entered:
        adult[entered] = 7_360
    deduction, award = results([("SOUTH_EAST", [adult], 0, {})])
    assert deduction[0] == pytest.approx(300, abs=0.01)
    assert award[0] == pytest.approx(1_840.40, abs=0.01)


@pytest.mark.parametrize("entered", [None, CHARGES, PENSION_CHARGE])
def test_the_part_of_a_charge_that_pay_brings_in_is_tax_on_the_pay(entered):
    """The tax is calculated: 420 + 7,360 = 7,780, of which 7,240 is due without
    pay, so 540 comes off. Main deducts 540 with the charge calculated, and 420
    with the same charge entered."""
    adult = {**MAIDSTONE, **({entered: 7_360} if entered else {})}
    deduction, award = results([("SOUTH_EAST", [adult], 0, {})])
    assert deduction[0] == pytest.approx(540, abs=0.01)
    assert award[0] == pytest.approx(1_888.40, abs=0.01)


@pytest.mark.parametrize("entered", [None, CHARGES, CHILD_BENEFIT_CHARGE])
@pytest.mark.parametrize(
    "tax, expected",
    [
        # 16,135 - 703, as on main in each case.
        (16_135, 15_432),
        # 17,432 + 1,054 - 703. Main has 17,432 with the charge entered.
        (None, 17_783),
    ],
)
def test_the_child_benefit_charge(entered, tax, expected):
    adult = {**CHILD_BENEFIT, **({entered: 1_054} if entered else {})}
    if tax:
        adult[TAX] = tax
    deduction, _ = results([("SOUTH_EAST", [adult], 1, {})])
    assert deduction[0] == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize(
    "charge, tax, expected",
    [
        # 300 more than the calculated charge is not explained by the pay, so
        # it is left out as well: 7,840 - 7,540. Main has 300 too.
        (7_660, 7_840, 300),
        # The tax calculated with it is 420 + 7,660, so 8,080 - 7,540 comes off.
        # Main has 420.
        (7_660, None, 540),
        # Less than the charge due without pay: all of it is left out. Main and
        # this change both deduct 7,540 - 100.
        (100, 7_540, 7_440),
        # No charge: the whole tax on pay and pension. 420 on main too.
        (0, None, 420),
    ],
)
def test_an_entered_charge_that_differs_from_the_calculated_one(charge, tax, expected):
    adult = {**MAIDSTONE, CHARGES: charge}
    if tax:
        adult[TAX] = tax
    deduction, _ = results([("SOUTH_EAST", [adult], 0, {})])
    assert deduction[0] == pytest.approx(expected, abs=0.01)


def test_a_charge_that_nothing_explains_is_left_out():
    """Tax of 200 entered, 100 of it an entered charge with nothing behind it.
    The deduction is 100, and nothing if all the tax is a charge."""
    adult = {"private_pension_income": 14_070, "employment_income": 600}
    claims = [
        ("SOUTH_EAST", [{**adult, TAX: 200, CHARGES: 100}], 0, {}),
        ("SOUTH_EAST", [{**adult, TAX: 100, CHARGES: 100}], 0, {}),
    ]
    deduction, award = results(claims)
    np.testing.assert_allclose(deduction, [100, 0], atol=0.01)
    np.testing.assert_allclose(award, [1_800.40, 1_780.40], atol=0.01)


def draw_claims(seed, number=160):
    """Pensioners in the four nations, most with a charge that pay can move."""
    rng = np.random.default_rng(seed)

    def money(low, high, chance):
        return round(float(rng.uniform(low, high)), 2) if rng.random() < chance else 0

    claims = []
    for index in range(number):
        adults = []
        for _ in range(int(rng.integers(1, 3))):
            high = rng.random() < 0.6
            adults.append(
                {
                    "private_pension_income": money(
                        *((45_000, 95_000) if high else (9_000, 30_000)), 1
                    ),
                    "employment_income": money(100, 15_000, 0.7),
                    "self_employment_income": money(100, 9_000, 0.15),
                    "savings_interest_income": money(10, 6_000, 0.3),
                    "dividend_income": money(10, 4_000, 0.2),
                    "gift_aid": money(10, 900, 0.15),
                    "pension_annual_allowance_chargeable_amount": money(
                        500, 40_000, 0.4
                    ),
                }
            )
        claims.append((REGIONS[index % 4], adults, int(rng.integers(0, 3)), {}))
    return claims


@pytest.mark.parametrize("tax_entered", [False, True])
def test_each_charge_entered_gives_the_award_of_the_same_charge_calculated(
    tax_entered,
):
    claims = draw_claims(seed=3013)
    names = (CHARGES, CHILD_BENEFIT_CHARGE, PENSION_CHARGE)
    calculated = simulate(claims)
    amounts = {
        name: np.asarray(calculated.calculate(name, YEAR), dtype=float)
        for name in (*names, TAX)
    }
    assert (amounts[CHILD_BENEFIT_CHARGE] > 0).sum() > 20
    assert (amounts[PENSION_CHARGE] > 0).sum() > 40

    def enter(entered):
        """The claims with the calculated amounts entered, and 70% of the tax."""
        copies, person = [], 0
        for region, adults, children, benunit in claims:
            copied = []
            for adult in adults:
                extra = {name: float(amounts[name][person]) for name in entered}
                if tax_entered:
                    extra[TAX] = round(0.7 * float(amounts[TAX][person]), 2)
                copied.append({**adult, **extra})
                person += 1
            person += children
            copies.append((region, copied, children, benunit))
        return copies

    great_britain = np.array([claim[0] != "NORTHERN_IRELAND" for claim in claims])
    expected = results(enter(()))
    assert not expected[1][~great_britain].any()
    for entered in ((CHARGES,), (CHILD_BENEFIT_CHARGE,), (PENSION_CHARGE,), names):
        actual = results(enter(entered))
        # Northern Ireland has rate rebates instead, so it has no pensioner
        # scheme whose deduction this could be. Its award stays nil.
        for got, wanted, rows in zip(actual, expected, (great_britain, slice(None))):
            np.testing.assert_allclose(
                got[rows], wanted[rows], atol=0.05, err_msg=str(entered)
            )


def test_working_age_rows_of_the_pensioner_variable_stay_as_on_main():
    """A couple aged 40: 12,000 of pension and 6,000 of interest, and 14,070 of
    pension. No working-age scheme reads this variable. Main has 138 and 48."""
    adults = [
        {"age": 40, "private_pension_income": 12_000, "savings_interest_income": 6_000},
        {"age": 40, "private_pension_income": 14_070},
    ]
    simulation = simulate([("SOUTH_EAST", adults, 0, {})])
    values = simulation.calculate(
        "council_tax_reduction_income_tax_on_other_counted_income", YEAR
    )
    np.testing.assert_allclose(np.asarray(values), [138, 48], atol=0.01)
    assert simulation.calculate(DEDUCTION, YEAR)[0] == pytest.approx(300, abs=0.01)
