"""The tax a pensioner Council Tax Reduction scheme deducts, against exact arithmetic.

England SI 2012/2885 Sch 1 para 17(13), Wales WSI 2013/3029 Sch 1 para 11(13)
and Scotland SSI 2012/319 reg 31(12) disregard any amount payable by way of
tax on income taken into account. Tax payable is the ceiling: the Step 7
charges of ITA 2007 s. 23 that would be due without any pay are not tax on
income that the schemes count, and a landlord's finance-cost reduction (ITTOIA
2005 s. 274A) lowers the tax payable on the rest of their income.

The claimants are drawn from a fixed seed. Each expected amount is worked out
in exact fractions, without the model's formulas, for income below the point
at which the Personal Allowance tapers and with no Marriage Allowance.
"""

from fractions import Fraction

import numpy as np
import pytest

from policyengine_uk import Simulation

YEAR = 2026
DEDUCTION = "council_tax_reduction_tax_deduction"
TAX = "income_tax_before_winter_fuel_payment_charge"
REGIONS = ("SOUTH_EAST", "WALES", "SCOTLAND")
PERSONAL_ALLOWANCE = 12_570
# The upper limit of taxable income in each band, and its rate in per cent.
UK_BANDS = ((37_700, 20), (112_570, 40))
SCOTTISH_BANDS = ((3_967, 19), (16_956, 20), (31_092, 21), (62_430, 42), (112_570, 45))
CLAIMS = 900


def ordinary_tax(region, income, property_profit=0, finance_costs=0):
    """Tax on pensions, pay and property profit, less the finance-cost reduction."""
    taxable = max(0, income + property_profit - PERSONAL_ALLOWANCE)
    tax, lower = Fraction(0), 0
    for upper, rate in SCOTTISH_BANDS if region == "SCOTLAND" else UK_BANDS:
        tax += Fraction(max(0, min(taxable, upper) - lower) * rate, 100)
        lower = upper
    # ITTOIA 2005 s. 274AA: the least of the costs, the profits and the income
    # above the allowance, at the 20% basic rate in every nation in 2026.
    reduction = Fraction(min(finance_costs, property_profit, taxable), 5)
    return max(Fraction(0), tax - reduction)


def draw_claims(seed):
    rng = np.random.default_rng(seed)

    def money(high, chance):
        return int(rng.integers(1, high)) if rng.random() < chance else 0

    claims = []
    for index in range(CLAIMS):
        people = []
        # A finance-cost reduction at 20% can lower the tax on a pension only
        # where the rent bears 19%, so draw more claims in that band.
        starter_rate = REGIONS[index % 3] == "SCOTLAND" and rng.random() < 0.7
        for _ in range(int(rng.integers(1, 3))):
            pension = int(
                rng.integers(*((12_600, 16_400) if starter_rate else (8_000, 45_000)))
            )
            share = min(money(5_000, 0.5), pension)
            profit = money(3_000 if starter_rate else 12_000, 0.7)
            people.append(
                {
                    "private_pension_income": pension,
                    "part_2_capital_income_in_private_pension": share,
                    "employment_income": money(20_000, 0.4),
                    "property_income": profit,
                    "property_finance_costs": money(12_000, 0.7) if profit else 0,
                }
            )
        claims.append((REGIONS[index % 3], people))
    return claims


def simulate(claims, capital=10_000, children=None):
    """At £10,000 of Part 2 capital the schemes leave out its income (England
    Sch 5 para 22). Above that they count it."""
    situation = {"people": {}, "benunits": {}, "households": {}}
    for index, (region, people) in enumerate(claims):
        names = []
        for number, inputs in enumerate(people):
            share = inputs["part_2_capital_income_in_private_pension"]
            name = f"person{index}_{number}"
            names.append(name)
            situation["people"][name] = {
                "age": 70,
                "uses_property_allowance": False,
                "would_claim_marriage_allowance": False,
                "part_2_capital_income": share,
                "part_2_capital_value": capital if number == 0 else 0,
                **inputs,
            }
        for number in range(children[index] if children else 0):
            names.append(f"child{index}_{number}")
            situation["people"][names[-1]] = {"age": 5 + number}
        situation["benunits"][f"benunit{index}"] = {
            "members": names,
            "is_married": len(people) == 2,
            "would_claim_uc": False,
            "would_claim_child_benefit": True,
        }
        situation["households"][f"household{index}"] = {
            "members": names,
            "region": region,
        }
    for group in situation.values():
        for entity in group.values():
            for name, value in entity.items():
                if name != "members":
                    entity[name] = {YEAR: value}
    return Simulation(situation=situation)


def parts(region, person):
    """The person's tax, their tax without pay, and the tax on the counted
    pension, which is no more than the tax without pay."""
    pension = person["private_pension_income"]
    share = person["part_2_capital_income_in_private_pension"]
    property_income = person["property_income"], person["property_finance_costs"]
    whole = ordinary_tax(
        region, pension + person["employment_income"], *property_income
    )
    without_pay = ordinary_tax(region, pension, *property_income)
    return whole, without_pay, min(ordinary_tax(region, pension - share), without_pay)


def compare(simulation, expected, claims):
    actual = np.asarray(simulation.calculate(DEDUCTION, YEAR), dtype=float)
    expected = np.array([float(value) for value in expected])
    wrong = np.flatnonzero(np.abs(actual - expected) > 0.02)
    assert not len(wrong), [(claims[i], actual[i], expected[i]) for i in wrong[:3]]


def test_deduction_is_the_tax_on_pay_and_the_counted_pension():
    """With calculated tax: the tax the pay adds, and the tax on the pension
    that counts, up to the tax that would be due without the pay."""
    claims = draw_claims(seed=3013)
    simulation = simulate(claims)
    expected, limited = [], 0
    for region, people in claims:
        amounts = [parts(region, person) for person in people]
        expected.append(sum(w - without + kept for w, without, kept in amounts))
        limited += any(
            person["part_2_capital_income_in_private_pension"]
            and ordinary_tax(region, person["private_pension_income"]) > without
            for person, (_, without, _) in zip(people, amounts)
        )
    # Enough claimants have both a pension share left out and a finance-cost
    # reduction that limits the tax on the rest.
    assert limited > 50
    compare(simulation, expected, claims)


def test_supplied_tax_and_charges_limit_the_deduction():
    """With tax and Step 7 charges supplied, and pay in every claim, the
    deduction is no more than the couple's tax less their charges."""
    rng = np.random.default_rng(1)
    claims, expected, limited = [], [], 0
    for region, people in draw_claims(seed=17):
        people[0]["employment_income"] = people[0]["employment_income"] or 600
        tax = charges = calculated = counted = 0
        for person in people:
            whole, without_pay, kept = parts(region, person)
            charge = int(rng.integers(0, 3_000)) if rng.random() < 0.6 else 0
            supplied = int(float(whole + charge) * rng.choice([0, 0.3, 0.7, 1, 1.2]))
            person.update({"income_tax_charges": charge, TAX: supplied})
            tax += supplied
            charges += charge
            calculated += without_pay + charge
            counted += kept
        attributed = max(0, tax - calculated) + counted
        available = max(0, tax - charges)
        limited += charges > 0 and available < attributed
        claims.append((region, people))
        expected.append(min(attributed, available))
    assert limited > 200
    compare(simulate(claims), expected, claims)


def test_leaving_out_a_pension_share_never_raises_the_deduction():
    """Moving from £10,001 to £10,000 of Part 2 capital takes the share out of
    income, so it can only lower the deduction."""
    claims = draw_claims(seed=22)
    counted = np.asarray(simulate(claims, capital=10_001).calculate(DEDUCTION, YEAR))
    left_out = simulate(claims)
    deduction = np.asarray(left_out.calculate(DEDUCTION, YEAR))
    tax = np.asarray(left_out.calculate(TAX, YEAR, map_to="benunit"))
    assert np.all(deduction >= 0)
    assert np.all(deduction <= tax + 0.02)
    assert np.all(deduction <= counted + 0.02)
    assert np.any(deduction < counted - 1)


def test_deduction_with_other_uncounted_income_and_child_benefit_charges():
    """With interest, dividends and trust income the schemes leave out, and
    children, the deduction is no more than the couple's tax less the Child
    Benefit charge they would pay without the pay. Where every receipt counts,
    it is that amount. A second simulation without pay gives the charge."""
    rng = np.random.default_rng(23)
    claims = draw_claims(seed=23)
    children = [int(number) for number in rng.integers(0, 3, CLAIMS)]
    everything_counts = []
    for index, (_, people) in enumerate(claims):
        plain = index % 5 < 2
        for person in people:
            if rng.random() < 0.4:
                person["private_pension_income"] += int(rng.integers(20_000, 50_000))
            if plain:
                person["property_income"] = person["property_finance_costs"] = 0
                continue
            person["savings_interest_income"] = int(rng.integers(0, 9_000))
            person["dividend_income"] = int(rng.integers(0, 6_000))
            person["other_investment_income"] = int(rng.integers(0, 3_000))
        everything_counts.append(plain)
    everything_counts = np.array(everything_counts)

    without_pay = simulate(
        [
            (region, [{**person, "employment_income": 0} for person in people])
            for region, people in claims
        ],
        children=children,
    )
    charges = without_pay.calculate("income_tax_charges", YEAR, map_to="benunit")
    charges = np.asarray(charges, dtype=float)
    deductions = []
    for capital in (10_000, 10_001):
        simulation = simulate(claims, capital, children)
        tax = np.asarray(simulation.calculate(TAX, YEAR, map_to="benunit"), float)
        deduction = np.asarray(simulation.calculate(DEDUCTION, YEAR), dtype=float)
        assert np.all(deduction >= 0)
        assert np.all(deduction <= tax - charges + 0.05)
        deductions.append(deduction)
    left_out, counted = deductions
    assert np.all(left_out <= counted + 0.05)
    assert (everything_counts & (charges > 0)).sum() > 50
    np.testing.assert_allclose(
        counted[everything_counts], (tax - charges)[everything_counts], atol=0.05
    )


@pytest.mark.parametrize(
    "year, costs, tax", [(2026, 100, 574.70), (2027, 1_000, 525.70)]
)
def test_finance_costs_beside_a_pension_share_left_out(year, costs, tax):
    """A Scottish pensioner has £15,600 of pension, £600 of it left out, and
    property profit equal to its finance costs. The £15,000 that counts bears
    (£15,000 - £12,570) x 19% = £461.70. The tax payable is more than that:
    £3,130 x 19% - £20 in 2026, and £4,030 x 19% - £240 in 2027, when the
    reduction is at 24%. So the £461.70 comes off in full."""
    simulation = Simulation(
        situation={
            "people": {
                "person": {
                    "age": {year: 72},
                    "private_pension_income": {year: 15_600},
                    "part_2_capital_income": {year: 600},
                    "part_2_capital_income_in_private_pension": {year: 600},
                    "part_2_capital_value": {year: 10_000},
                    "property_income": {year: costs},
                    "property_finance_costs": {year: costs},
                    "uses_property_allowance": {year: False},
                }
            },
            "benunits": {"benunit": {"members": ["person"]}},
            "households": {
                "household": {
                    "members": ["person"],
                    "region": {year: "SCOTLAND"},
                    "council_tax": {year: 2_000},
                }
            },
        }
    )
    assert simulation.calculate(TAX, year)[0] == pytest.approx(tax, abs=0.01)
    assert simulation.calculate(DEDUCTION, year)[0] == pytest.approx(461.70, abs=0.01)
    if year == 2026:
        # £2,000 - 20% x (£15,000 - £461.70 - £13,312).
        award = simulation.calculate("council_tax_reduction", year)[0]
        assert award == pytest.approx(1_754.74, abs=0.01)


def couple(region, first, second, marriage_allowance=None):
    """A married couple's deduction and award, with £2,000 of council tax."""
    people = {
        name: {key: {YEAR: value} for key, value in inputs.items()}
        for name, inputs in (("first", first), ("second", second))
        if inputs
    }
    names = list(people)
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": {
                "benunit": {
                    "members": names,
                    "is_married": {YEAR: len(names) == 2},
                    "would_claim_uc": {YEAR: False},
                }
            },
            "households": {
                "household": {
                    "members": names,
                    "region": {YEAR: region},
                    "council_tax": {YEAR: 2_000},
                }
            },
        }
    )
    if marriage_allowance is not None:
        transferred = np.asarray(simulation.calculate("marriage_allowance", YEAR))
        assert transferred.max() == marriage_allowance
    return [
        float(simulation.calculate(name, YEAR)[0])
        for name in (DEDUCTION, "council_tax_reduction")
    ]


# One partner of 69 with rent that the schemes leave out, and one of 55.
LANDLORD = {
    "age": 69,
    "state_pension_reported": 12_700,
    "employment_income": 5_000,
    "property_income": 4_000,
}
DONOR = {"age": 55, "private_pension_income": 13_738.86}


@pytest.mark.parametrize("rent", [0, 4_000])
def test_a_marriage_allowance_is_not_lost_between_pay_and_rent(rent):
    """The landlord's £17,700 without the rent bears 3,967 x 19% + 1,163 x 20% =
    £986.33, less 1,260 x 20% = £252. The donor's £13,738.86 less an allowance of
    £11,310 bears £461.48. Together £1,195.81, with or without the rent. With it,
    main has £1,246.78 and an award of £52.42."""
    landlord = {**LANDLORD, "property_income": rent}
    deduction, award = couple("SCOTLAND", landlord, DONOR, marriage_allowance=1_260)
    assert deduction == pytest.approx(1_195.81, abs=0.02)
    assert award == pytest.approx(42.23, abs=0.02)


def test_the_same_couple_without_pay():
    """Without pay or rent, £130 of the landlord's pension is taxed: £24.70, less
    than the reduction. So the deduction is the donor's £461.48. Main has
    £246.78, because leaving out the rent undoes the transfer."""
    landlord = {**LANDLORD, "employment_income": 0}
    deduction, _ = couple("SCOTLAND", landlord, DONOR, marriage_allowance=1_260)
    assert deduction == pytest.approx(461.48, abs=0.02)


def test_an_allowance_that_the_rent_uses_up_beside_pay():
    """England, no Marriage Allowance. £14,582 of State Pension and pay bears
    2,012 x 20% = £402.40, and the partner's £13,639 bears £213.80: £616.20.
    Main has £1,000."""
    landlord = {
        "age": 70,
        "state_pension_reported": 9_582,
        "employment_income": 5_000,
        "property_income": 5_969,
    }
    partner = {"age": 70, "private_pension_income": 13_639}
    deduction, _ = couple("SOUTH_EAST", landlord, partner, marriage_allowance=0)
    assert deduction == pytest.approx(616.20, abs=0.02)
    # Alone, nothing holds a relief that the couple didn't have, so pay stays the
    # top slice of the income: 5,000 x 20%, as on main.
    deduction, _ = couple("SOUTH_EAST", landlord, None)
    assert deduction == pytest.approx(1_000, abs=0.02)


@pytest.mark.parametrize(
    "name",
    [
        TAX,
        "pension_credit_income_tax_without_employment_income",
        "pension_credit_income_tax_without_earnings",
    ],
)
def test_an_entered_assessment_keeps_the_limit(name):
    """Each entered at the calculated amount: tax of £1,786.33 - £252 =
    £1,534.33 for the landlord with the rent and £461.48 for the donor, and
    without pay £534.33 and £461.48. Main has £1,246.78 in each case."""
    amounts = (1_534.33, 461.48) if name == TAX else (534.33, 461.48)
    deduction, _ = couple(
        "SCOTLAND",
        {**LANDLORD, name: amounts[0]},
        {**DONOR, name: amounts[1]},
    )
    assert deduction == pytest.approx(1_195.81, abs=0.02)
