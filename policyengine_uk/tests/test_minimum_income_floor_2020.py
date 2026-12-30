"""Annual UC for a 40-year-old working 35 hours a week, with no housing costs."""

import pytest

from policyengine_uk import Simulation


def household(
    year,
    *,
    profit=2_000,
    employee=False,
    startup=False,
    partner=False,
    region="LONDON",
    area=None,
    council_tax=None,
    rent=0,
    pensioner_partner=False,
    award=None,
):
    income = "employment_income" if employee else "self_employment_income"
    people = {
        "worker": {
            "age": {year: 40},
            "hours_worked": {year: 35 * 52},
            income: {year: profit},
            "uc_is_in_startup_period": {year: startup},
        }
    }
    if partner:
        people["partner"] = {"age": {year: 40}, "employment_income": {year: 3_000}}
    if pensioner_partner:
        people["worker"]["age"] = {year: 60}
        people["partner"] = {"age": {year: 70}}
    family = {"members": list(people), "would_claim_uc": {year: True}}
    if award is not None:
        family["universal_credit"] = {year: award}
    home = {
        "members": list(people),
        "region": {year: region},
        "tenure_type": {year: "RENT_FROM_COUNCIL" if rent else "OWNED_OUTRIGHT"},
        "rent": {year: rent},
    }
    if council_tax is not None:
        home["council_tax"] = {year: council_tax}
    if area is not None:
        home["local_authority"] = {year: area}
    return Simulation(
        situation={
            "people": people,
            "benunits": {"family": family},
            "households": {"home": home},
        }
    )


def test_self_employed_with_low_profit_2020():
    sim = household(2020)
    # SI 2020/371 regs 2 and 3. No work allowance or tax on £2,000.
    assert sim.calculate("universal_credit", 2020)[0] == pytest.approx(
        12 * 409.89 - 0.63 * 2_000, abs=0.01
    )
    assert sim.calculate("uc_earned_income", 2020)[0] == 2_000


@pytest.mark.parametrize("year", [2019, 2022])
def test_full_floor_outside_suspension(year):
    sim = household(year)
    assert sim.calculate("uc_mif_applies", year)[0]
    assert sim.calculate("universal_credit", year)[0] == 0


@pytest.mark.parametrize("region", ["LONDON", "NORTHERN_IRELAND"])
def test_five_periods_without_floor_in_2021(region):
    sim = household(2021, region=region)
    # SI 2021/807 and SR 2021/209 reg 2(2): an August decision restores the
    # floor in September. April to August pay 5 x (£411.51 - £105).
    assert sim.calculate("universal_credit", 2021)[0] == pytest.approx(
        5 * (324.84 + 86.67 - 0.63 * 2_000 / 12), abs=0.01
    )
    gross = 8.91 * 35 * 52
    floor = gross - (gross - 12_570) * 0.20 - 52 * 3.05 - (gross - 9_568) * 0.09
    assert sim.calculate("uc_earned_income", 2021)[0] == pytest.approx(
        (5 * 2_000 + 7 * floor) / 12, abs=0.01
    )


@pytest.mark.parametrize("facts", [{"employee": True}, {"startup": True}])
@pytest.mark.parametrize(
    "year, allowance", [(2020, 12 * 409.89), (2021, 12 * 324.84 + 6 * 86.67)]
)
def test_no_floor_for_employee_or_startup(year, allowance, facts):
    sim = household(year, **facts)
    assert not sim.calculate("uc_mif_applies", year)[0]
    # SI 2021/1283 regs 1-2. £2,000/12 at 63% for eight periods and
    # 55% for four, rounded each month under UC reg 6(1).
    deduction = 8 * 105 + 4 * 91.67 if year == 2021 else 0.63 * 2_000
    assert sim.calculate("universal_credit", year)[0] == pytest.approx(
        allowance - deduction, abs=0.01
    )


@pytest.mark.parametrize(
    # SI 2021/807 reg 2(2): through August, 5 x (£596.58 - £262.50).
    "year, months, monthly",
    [(2020, 12, 594.04), (2021, 5, 509.91 + 86.67)],
)
def test_couple_counts_both_actual_earnings_during_suspension(year, months, monthly):
    sim = household(year, partner=True)
    assert sim.calculate("universal_credit", year)[0] == pytest.approx(
        months * (monthly - 0.63 * (2_000 + 3_000) / 12), abs=0.01
    )


@pytest.mark.parametrize("rent", [0, 2_300, 2_450])
def test_earnings_that_use_up_every_month_leave_no_award(rent):
    # 63% of these earnings is more than the most any month allows. A fraction
    # of a penny left over would count as an award in Council Tax Reduction.
    sim = household(2021, profit=13_000, rent=rent)
    assert sim.calculate("universal_credit_pre_benefit_cap", 2021)[0] == 0
    assert not sim.calculate("is_uc_entitled", 2021)[0]


# Council Tax Reduction on a bill of £1,500. Each place's scheme takes the
# Department's own figures for an award of Universal Credit: 20% of earnings
# plus the award, less the maximum amount (WSI 2013/3029 Sch 6 paras 3 and 9;
# the default scheme's para 37 in London). With no work allowance that income
# is 37% of earnings at the 63% taper, rising to 45% at the 55% taper.
PLACES = [
    {"region": "WALES"},
    {"area": "MERTON"},
    {"area": "WESTMINSTER"},
    {"area": "KINGSTON_UPON_THAMES"},
]


def reduction(year, **facts):
    sim = household(year, council_tax=1_500, **facts)
    return sim.calculate("council_tax_benefit", year)[0]


def on_award(earnings):
    return 1_500 - 0.20 * 0.37 * earnings


@pytest.mark.parametrize("place", PLACES)
@pytest.mark.parametrize("facts, earnings", [({}, 2_000), ({"partner": True}, 5_000)])
def test_council_tax_reduction_without_floor(place, facts, earnings):
    # The award lasts all of 2020-21.
    assert reduction(2020, **place, **facts) == pytest.approx(
        on_award(earnings), abs=0.01
    )
    # SI 2021/807 reg 2(2): 5 months through August on UC, then 7 without.
    # Deduct 5/12 of 20% of 37% of the year's earnings from the bill.
    assert reduction(2021, **place, **facts) == pytest.approx(
        (5 * on_award(earnings) + 7 * 1_500) / 12, abs=0.01
    )


def test_council_tax_reduction_for_couple_with_a_partner_of_pension_age():
    # With an award the working-age rules apply, without one the pensioners'.
    # In London the two rules belong to different schemes, and the model keeps
    # the pensioners' reduction for all of 2021-22.
    wales = {"region": "WALES", "pensioner_partner": True}
    london = {"area": "MERTON", "pensioner_partner": True}
    for place in (wales, london):
        assert reduction(2020, **place) == pytest.approx(on_award(2_000), abs=0.01)
    # SI 2021/807 reg 2(2): Wales deducts 5/12 of £148 through August.
    assert reduction(2021, **wales) == pytest.approx(
        (5 * on_award(2_000) + 7 * 1_500) / 12, abs=0.01
    )
    assert reduction(2021, **london) == pytest.approx(1_500, abs=0.01)


# SI 2021/807 reg 2(2): Newham deducts 5/12 of £148 from £1,350.
@pytest.mark.parametrize("year, share", [(2020, 1), (2021, 5 / 12)])
def test_newham_covers_ninety_percent_of_the_bill(year, share):
    assert reduction(year, area="NEWHAM") == pytest.approx(
        0.90 * 1_500 - share * 0.20 * 0.37 * 2_000, abs=0.01
    )


@pytest.mark.parametrize("place", PLACES)
def test_council_tax_reduction_with_an_award_all_year(place):
    # Rent of £8,000 leaves an award when the floor applies too.
    assert reduction(2020, rent=8_000, **place) == pytest.approx(
        on_award(2_000), abs=0.01
    )
    # SI 2021/807 reg 2(2): five months at actual earnings, seven at the
    # floor net of income tax and Class 2 and Class 4 contributions.
    gross = 8.91 * 35 * 52
    floor = gross - (gross - 12_570) * 0.20 - 52 * 3.05 - (gross - 9_568) * 0.09
    # SI 2021/1283 regs 1-2 and UC reg 6. £8,000/12 rent gives six
    # maxima of £1,078.18 and six of £991.51. Deduct 63% of actual
    # earnings, then 63% and 55% of the floor in successive periods.
    award = 6 * (1_078.18 + 991.51) - (5 * 105 + 3 * 773.33 + 4 * 675.13)
    earnings = (5 * 2_000 + 7 * floor) / 12
    # CTR counts earnings plus the award less the annual maximum.
    expected = 1_500 - 0.20 * (earnings + award - 12_418.10)
    assert reduction(2021, rent=8_000, **place) == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize("place", PLACES)
@pytest.mark.parametrize("year", [2020, 2021])
@pytest.mark.parametrize("facts", [{"employee": True}, {"startup": True}])
def test_council_tax_reduction_where_no_floor_applies(place, year, facts):
    expected = on_award(2_000)
    if year == 2021:
        # SI 2021/1283 regs 1-2. The last four deductions are £91.67.
        # CTR takes 20% of earnings plus UC less the maximum, £158.664.
        award = 4_418.10 - 8 * 105 - 4 * 91.67
        expected = 1_500 - 0.20 * (2_000 + award - 4_418.10)
    assert reduction(year, **place, **facts) == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize("place", PLACES)
@pytest.mark.parametrize("year", [2019, 2022])
def test_council_tax_reduction_outside_suspension(place, year):
    # The floor leaves no award, and actual earnings count.
    assert reduction(year, **place) == pytest.approx(1_500, abs=0.01)


def test_entered_award_lasts_all_year():
    name = "council_tax_reduction_uc_award_only_in_suspended_months"
    assert household(2021, region="WALES").calculate(name, 2021)[0]
    assert not household(2021, region="WALES", award=1_000).calculate(name, 2021)[0]
    for year in (2019, 2020, 2022):
        assert not household(year, region="WALES").calculate(name, year)[0]
