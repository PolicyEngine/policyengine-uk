"""Later assessment periods under SI 2014/1230 regs 51 and 55 to 57.

Northern Ireland's SR 2016/226 regs 52 and 56 to 58 match them. Households are
made up, and every expected amount is worked out by hand in the test.
"""

import numpy as np
import pytest
from policyengine_uk import Simulation

ELEMENT = "uc_transitional_element"
DISREGARD = "uc_transitional_capital_disregard"
NATIONS = ["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
PERSON_FACTS = ("carer_element", "child_amount", "disabled_child_amount")


def months(start, count):
    """The calendar months in which consecutive assessment periods start."""
    first = np.datetime64(start[:7], "M")
    return [str(first + np.timedelta64(i, "M")) for i in range(count)]


def series(start, values):
    return dict(zip(months(start, len(values)), values))


def family(
    start="2025-04-17",
    periods=6,
    *,
    legacy=600,
    indicative=400,
    qualifying=True,
    country="ENGLAND",
    migration=None,
    adults=1,
    children=0,
    **facts,
):
    """One benefit unit. A fact is one value for every period, or a list."""
    defaults = {"standard_allowance": 400, "earned_income": 0}
    monthly = {}
    for name, value in {**defaults, **facts}.items():
        if value is None:
            continue
        values = value if isinstance(value, list) else [value] * periods
        monthly[name] = series(start, values)
    year = start[:4]
    unit = {
        "uc_migration_claim": {year: "QUALIFYING" if qualifying else "NOT_QUALIFYING"},
        "uc_migration_first_assessment_start": {year: start},
        "uc_migration_total_legacy_amount": {year: legacy},
        "uc_migration_indicative_amount": {year: indicative},
        **{f"uc_migration_{k}": {year: v} for k, v in (migration or {}).items()},
    }
    return {
        "year": year,
        "country": country,
        "adults": adults,
        "children": children,
        "unit": unit,
        "monthly": monthly,
    }


def simulate(*families, reform=None):
    """Person facts apply to the first child, or for carers the first adult.

    A name such as ``child_amount_2`` gives the second child's amount.
    """
    situation = {"people": {}, "benunits": {}, "households": {}}
    for i, spec in enumerate(families):
        adults = [f"adult{i}_{j}" for j in range(1, spec["adults"] + 1)]
        children = [f"child{i}_{j}" for j in range(1, spec["children"] + 1)]
        for name in adults:
            situation["people"][name] = {"age": {spec["year"]: 40}}
        for name in children:
            situation["people"][name] = {"age": {spec["year"]: 5}}
        unit = {"members": adults + children, **spec["unit"]}
        for fact, values in spec["monthly"].items():
            base, _, position = fact.rpartition("_")
            if not position.isdigit():
                base, position = fact, "1"
            if base in PERSON_FACTS:
                group = adults if base == "carer_element" else children
                target = situation["people"][group[int(position) - 1]]
            else:
                target = unit
            target[f"uc_transitional_{base}"] = values
        situation["benunits"][f"unit{i}"] = unit
        situation["households"][f"home{i}"] = {
            "members": adults + children,
            "country": {spec["year"]: spec["country"]},
        }
    return Simulation(situation=situation, reform=reform)


def follow(spec, count=None, variable=ELEMENT, reform=None):
    """One family's amounts in each assessment period."""
    start = spec["unit"]["uc_migration_first_assessment_start"][spec["year"]]
    count = count or len(spec["monthly"]["earned_income"])
    sim = simulate(spec, reform=reform)
    return [
        round(float(sim.calculate(variable, month)[0]), 2)
        for month in months(start, count)
    ]


@pytest.mark.parametrize("country", NATIONS)
def test_each_rise_reduces_the_element_for_good(country):
    # £600 - £400 = £200. April's rise of £6.20 leaves £193.80. A £50 rise in
    # rent leaves £143.80. The later fall in rent gives nothing back.
    spec = family(
        "2026-02-10",
        6,
        country=country,
        standard_allowance=[400, 400, 406.20, 406.20, 406.20, 406.20],
        housing_costs_element=[500, 500, 500, 550, 520, 520],
    )
    assert follow(spec) == [200, 200, 193.80, 143.80, 143.80, 143.80]


def test_a_rise_is_not_offset_by_another_elements_fall():
    # Rent falls £100 in the month a £90 health element starts: 200 - 90.
    spec = family(
        periods=3, housing_costs_element=[500, 400, 400], lcw_element=[0, 90, 90]
    )
    assert follow(spec) == [200, 110, 110]


def test_an_element_reduced_to_nil_stays_nil():
    # The rise of £200 is exactly the element; a penny less leaves a penny.
    for rise, left in ((200, 0), (199.99, 0.01), (250, 0)):
        spec = family(periods=4, housing_costs_element=[0, rise, 0, 0])
        assert follow(spec) == [200, left, left, left]


def test_rises_before_the_first_period_do_not_count():
    # Reg 55(2)(a): the first period has the initial amount.
    spec = family(periods=2, lcwra_element=[423.27, 423.27])
    assert follow(spec) == [200, 200]


def test_each_child_is_compared_with_the_same_child():
    # One child's £292.81 stops as another's starts: 600 - 292.81 = 307.19.
    spec = family(
        periods=3,
        legacy=1000,
        children=2,
        child_amount=[292.81, 0, 0],
        child_amount_2=[0, 292.81, 292.81],
    )
    assert follow(spec) == [600, 307.19, 307.19]
    # A disabled child addition of £158.76 replaced by one of £495.87 is a
    # rise of £337.11: 600 - 337.11 = 262.89.
    spec = family(
        periods=2,
        legacy=1000,
        children=1,
        child_amount=292.81,
        disabled_child_amount=[158.76, 495.87],
    )
    assert follow(spec) == [600, 262.89]


def test_childcare_costs_do_not_reduce_the_element():
    # Reg 55(4) leaves childcare out, so there is no input for it. The model's
    # own childcare element changes nothing.
    spec = family(periods=3)
    spec["unit"]["uc_childcare_element"] = {"2025": 6_000}
    assert follow(spec) == [200, 200, 200]


@pytest.mark.parametrize(
    "country, start, left",
    [
        # Changes start in the second period. Before the amendment the whole
        # £354.28 counts: 600 - 354.28 = 245.72. After it, the difference
        # from £132.89 does: 600 - 221.39 = 378.61.
        ("ENGLAND", "2022-06-24", 245.72),
        ("ENGLAND", "2022-06-25", 378.61),
        ("SCOTLAND", "2022-06-25", 378.61),
        ("WALES", "2022-06-25", 378.61),
        ("NORTHERN_IRELAND", "2022-06-30", 245.72),
        ("NORTHERN_IRELAND", "2022-07-01", 378.61),
    ],
)
def test_the_higher_health_element_replacing_the_lower(country, start, left):
    spec = family(
        start,
        2,
        country=country,
        legacy=1000,
        lcw_element=[132.89, 0],
        lcwra_element=[0, 354.28],
    )
    assert follow(spec) == [600, left]


@pytest.mark.parametrize("country", NATIONS)
@pytest.mark.parametrize(
    "start, carer, lcw, lcwra, left",
    [
        # Carer element £209.34 replaced by the higher health element £429.80.
        # Up to 29 October 2026 all of it counts: 600 - 429.80 = 170.20. From
        # 30 October only the net rise does: 600 - 220.46 = 379.54.
        ("2026-09-29", [209.34, 0], 0, [0, 429.80], 170.20),
        ("2026-09-30", [209.34, 0], 0, [0, 429.80], 379.54),
        # The other way round there is no net rise.
        ("2026-09-29", [0, 209.34], 0, [429.80, 0], 390.66),
        ("2026-09-30", [0, 209.34], 0, [429.80, 0], 600),
        # The lower health element, £163.73, replaced by the carer element:
        # 209.34 - 163.73 = 45.61, and 600 - 45.61 = 554.39.
        ("2026-09-30", [0, 209.34], [163.73, 0], 0, 554.39),
        ("2026-09-30", [209.34, 0], [0, 163.73], 0, 600),
        # Nothing stops, so nothing is taken off the new element.
        ("2026-09-30", [209.34, 209.34], 0, [0, 429.80], 170.20),
    ],
)
def test_carer_and_health_elements_replacing_each_other(
    country, start, carer, lcw, lcwra, left
):
    spec = family(
        start,
        2,
        country=country,
        legacy=1000,
        carer_element=carer,
        lcw_element=lcw,
        lcwra_element=lcwra,
    )
    assert follow(spec) == [600, left]


@pytest.mark.parametrize(
    "left, facts",
    [
        # Two carer elements stop and a health element starts. It replaces one
        # of them: 600 - (429.80 - 209.34).
        (379.54, dict(carer_element=[209.34, 0], carer_element_2=[209.34, 0])),
        # The other way round, the second carer element is new:
        # 600 - 209.34.
        (390.66, dict(carer_element=[0, 209.34], carer_element_2=[0, 209.34])),
        # The lower health element gives way to the higher one in the period
        # that a carer element stops: 600 - (429.80 - 163.73).
        (333.93, dict(carer_element=[209.34, 0], lcw_element=[163.73, 0])),
    ],
)
def test_one_element_replaces_one_other(left, facts):
    lcwra = [429.80, 0] if facts["carer_element"][0] == 0 else [0, 429.80]
    spec = family("2026-09-30", 2, adults=2, legacy=1000, lcwra_element=lcwra, **facts)
    assert follow(spec) == [600, left]


def test_a_couples_two_carer_elements():
    # The element passing between partners is no rise. A second one is £201.68.
    passing = family(
        periods=2, adults=2, carer_element=[201.68, 0], carer_element_2=[0, 201.68]
    )
    second = family(
        periods=2,
        adults=2,
        legacy=1000,
        carer_element=201.68,
        carer_element_2=[0, 201.68],
    )
    assert follow(passing) == [200, 200]
    assert follow(second) == [600, 398.32]


def test_a_second_carer_element_that_returns():
    # Both rise by £3.37 in April 2024. The second returns in May, and before
    # 1 June 2025 counts only for its own rise: 200 - 3.37 - 3.37.
    spec = family(
        "2024-02-10",
        4,
        adults=2,
        carer_element=[198.31, 198.31, 201.68, 201.68],
        carer_element_2=[198.31, 0, 0, 201.68],
    )
    assert follow(spec) == [200, 200, 196.63, 193.26]


def test_the_higher_health_element_giving_way_to_two_elements():
    # The carer element replaces it, with no net rise. The lower health
    # element, £163.73, is new: 600 - 163.73 = 436.27.
    spec = family(
        "2026-09-30",
        2,
        legacy=1000,
        lcwra_element=[429.80, 0],
        lcw_element=[0, 163.73],
        carer_element=[0, 209.34],
    )
    assert follow(spec) == [600, 436.27]


@pytest.mark.parametrize(
    "start, left",
    [
        # Rent of £150 stops and returns at £160 in the third period. "Or
        # included again" was added on 1 June 2025. Before it, £10 is the rise.
        ("2025-03-31", 190),
        ("2025-04-01", 40),
    ],
)
def test_an_element_included_again(start, left):
    spec = family(start, 3, housing_costs_element=[150, 0, 160])
    assert follow(spec) == [200, 200, left]


@pytest.mark.parametrize("country", NATIONS)
def test_housing_element_after_housing_benefit_for_temporary_accommodation(country):
    # Reg 55(5A) from 1 June 2025; £150 of rent counts in full before that.
    for start, left in (("2025-04-30", 50), ("2025-05-01", 200)):
        spec = family(
            start,
            3,
            country=country,
            housing_costs_element=[0, 150, 150],
            housing_follows_housing_benefit=[False, True, False],
        )
        assert follow(spec) == [200, left, left]
    # A later rise in the same rent counts.
    spec = family(
        "2025-07-01",
        3,
        housing_costs_element=[0, 150, 155],
        housing_follows_housing_benefit=[False, True, True],
    )
    assert follow(spec) == [200, 200, 195]


@pytest.mark.parametrize("country", NATIONS)
def test_low_earnings_end_protection_in_the_fourth_period(country):
    # The threshold is £952 (reg 99(6)). Periods 2 to 4 are a penny below it,
    # so protection ends in period 5, and higher earnings don't restore it.
    spec = family(
        periods=6,
        country=country,
        administrative_earnings_threshold=952,
        earned_income=[952, 951.99, 951.99, 951.99, 2_000, 2_000],
    )
    assert follow(spec) == [200, 200, 200, 200, 0, 0]


@pytest.mark.parametrize(
    "earned",
    [
        # Below the threshold in the first period.
        [951.99, 0, 0, 0, 0, 0],
        # Exactly at the threshold in the third.
        [952, 0, 952, 0, 0, 952],
        # Only two in a row.
        [952, 0, 0, 1_000, 0, 0],
    ],
)
def test_earnings_that_do_not_end_protection(earned):
    spec = family(administrative_earnings_threshold=952, earned_income=earned)
    assert follow(spec) == [200] * 6


def test_the_minimum_income_floor_counts_as_enough_earnings():
    # In the first period it brings the claimant within the test; in the
    # third it breaks a run of low earnings.
    begins = family(
        administrative_earnings_threshold=952,
        earned_income=[100, 0, 0, 0, 0, 0],
        minimum_income_floor_applies=[True] + [False] * 5,
    )
    breaks = family(
        administrative_earnings_threshold=952,
        earned_income=[952, 0, 0, 0, 0, 0],
        minimum_income_floor_applies=[False, False, True, False, False, False],
    )
    assert follow(begins) == [200, 200, 200, 200, 0, 0]
    assert follow(breaks) == [200] * 6


@pytest.mark.parametrize(
    "start, expected",
    [
        # Reg 56(3)(a) fixes the first day's threshold from 30 January 2023.
        # The threshold rises from £600 to £700 in period 2; pay stays £650.
        ("2022-09-10", [200, 200, 200, 200, 0, 0]),
        ("2023-01-30", [200] * 6),
    ],
)
def test_the_threshold_of_the_first_day_applies_from_january_2023(start, expected):
    spec = family(
        start,
        earned_income=650,
        administrative_earnings_threshold=[600] + [700] * 5,
    )
    assert follow(spec) == expected


def test_the_first_days_threshold_applies_to_earlier_periods_too():
    # Pay of £400 is under the £494 of late 2022 but over the first day's
    # £355. The first test that could end protection is on 10 February 2023,
    # after the change, and compares all three periods with £355.
    spec = family(
        "2022-09-10",
        7,
        earned_income=[400, 500, 400, 400, 400, 400, 400],
        administrative_earnings_threshold=[355] + [494] * 4 + [617.50] * 2,
    )
    assert follow(spec) == [200] * 7


def test_the_threshold_belongs_to_the_first_period_with_an_award():
    spec = family(
        periods=5,
        award_status=status(*"EPPPP"),
        earned_income=1_000,
        administrative_earnings_threshold=[-1, 952, -1, -1, -1],
    )
    assert follow(spec) == [0, 200, 200, 200, 200]


@pytest.mark.parametrize("country", NATIONS)
def test_upper_age_waiver_has_its_own_earnings_test(country):
    # Reg 56(3A): 16 hours at £12.21 is 16 x 12.21 x 52 / 12 = £846.56 a
    # month. Low earnings from period 2 end protection only in period 13.
    waived = {"upper_age_waived": True}
    low = family(
        "2025-04-06", 12, country=country, migration=waived, earned_income=846.55
    )
    at_limit = family(
        "2025-04-06", 12, country=country, migration=waived, earned_income=846.56
    )
    assert follow(low) == [200] * 12
    assert follow(at_limit) == [200] * 12
    # April 2026's rate is £12.71: 16 x 12.71 x 52 / 12 = £881.23.
    pay = [2_000] * 9 + [846.55] * 3
    ends = family(
        "2025-04-06", 14, country=country, migration=waived, earned_income=pay + [0, 0]
    )
    assert follow(ends) == [200] * 12 + [0, 0]
    # An early run that has stopped does not end protection in period 13.
    pay = [0] * 11 + [2_000] * 3
    early = family(
        "2025-04-06", 14, country=country, migration=waived, earned_income=pay
    )
    assert follow(early) == [200] * 14
    # The floor is no help, and low pay in the first period doesn't excuse.
    floor = family(
        "2025-04-06",
        13,
        country=country,
        migration=waived,
        earned_income=100,
        minimum_income_floor_applies=True,
    )
    assert follow(floor) == [200] * 12 + [0]


@pytest.mark.parametrize("country", NATIONS)
def test_january_to_march_use_the_minimum_wage_then_in_force(country):
    # Pay of £850 is above 16 hours at 2025-26's £12.21 (£846.56) until March
    # 2026, and below £881.23 at £12.71 only from April. Period 14 starts on
    # 10 April, after periods that are not low.
    waived = {"upper_age_waived": True}
    spec = family(
        "2025-03-10",
        17,
        country=country,
        migration=waived,
        earned_income=[2_000] * 9 + [850] * 8,
    )
    # April, May and June are low, so protection ends in July, period 17.
    assert follow(spec) == [200] * 16 + [0]
    # 2024-25's rate is £11.44: 16 x 11.44 x 52 / 12 = £793.17.
    spec = family(
        "2024-06-10",
        13,
        country=country,
        migration=waived,
        earned_income=[2_000] * 7 + [800] * 6,
    )
    assert follow(spec) == [200] * 13


def test_projected_rates_also_start_in_april():
    # April 2027's £13.21 gives £915.89 until March 2028, so £925 is not low
    # until April, whatever later rate the model projects from then.
    spec = family(
        "2027-03-10",
        15,
        migration={"upper_age_waived": True},
        earned_income=[2_000] * 9 + [925] * 6,
    )
    assert follow(spec) == [200] * 15


def test_a_minimum_wage_reform_applies_from_its_own_day():
    # A reform for "2026" starts on 6 April. At £15 the threshold is £1,040,
    # so £1,000 is low from 10 April and protection ends on 10 July, period 16.
    spec = family(
        "2025-04-10",
        17,
        migration={"upper_age_waived": True},
        earned_income=1_000,
    )
    reform = {"gov.hmrc.minimum_wage.non_apprentice[4].amount": {"2026": 15}}
    assert follow(spec, reform=reform) == [200] * 15 + [0, 0]


@pytest.mark.parametrize(
    "start, pay, window, rate, expected",
    [
        # £15 from 1 January 2026 makes £1,000 low from 10 January (£1,040), so
        # protection ends on 10 April, period 14.
        ("2025-03-10", 1_000, "2026-01-01.2026-12-31", 15, [200] * 13 + [0] * 2),
        # £14 from 1 April 2028 leaves January to March at £13.21 (£915.89).
        ("2027-03-10", 925, "2028-04-01.2032-12-31", 14, [200] * 15),
        # £14 from 1 January 2028 gives £970.67.
        ("2027-03-10", 925, "2028-01-01.2028-12-31", 14, [200] * 13 + [0] * 2),
    ],
)
def test_minimum_wage_reforms_keep_their_own_dates(start, pay, window, rate, expected):
    spec = family(
        start,
        15,
        migration={"upper_age_waived": True},
        earned_income=[2_000] * 9 + [pay] * 6,
    )
    reform = {"gov.hmrc.minimum_wage.non_apprentice[4].amount": {window: rate}}
    assert follow(spec, reform=reform) == expected


def test_a_reform_of_the_minimum_wage_moves_the_upper_age_test():
    # At £5 an hour the threshold is 16 x 5 x 52 / 12 = £346.67.
    spec = family(
        "2025-04-06",
        13,
        migration={"upper_age_waived": True},
        earned_income=400,
    )
    assert follow(spec) == [200] * 12 + [0]
    name = "gov.hmrc.minimum_wage.non_apprentice[4].amount"
    reform = {name: {"2024-01-01.2027-12-31": 5}}
    assert follow(spec, reform=reform) == [200] * 13


def test_only_the_last_exempt_periods_need_earnings_over_pension_age():
    waived = {"upper_age_waived": True}
    for missing, left in ((9, 200), (10, 0)):
        earned = [2_000] * 14
        earned[missing - 1] = -1
        spec = family("2025-04-06", 14, migration=waived, earned_income=earned)
        assert follow(spec)[12:] == [left] * 2


@pytest.mark.parametrize("country", NATIONS)
@pytest.mark.parametrize("adults", [1, 2])
def test_a_couple_forming_or_separating_ends_protection(country, adults):
    spec = family(
        country=country,
        adults=adults,
        migration={"from_tax_credits": True, "capital": 20_000},
        capital=20_000,
        couple_formed_or_separated=[False, False, True, False, False, False],
    )
    assert follow(spec) == [200, 200, 0, 0, 0, 0]
    assert follow(spec, variable=DISREGARD) == [4_000, 4_000, 0, 0, 0, 0]


def status(*codes):
    names = {"P": "IN_PAYMENT", "E": "NO_AWARD_BECAUSE_OF_EARNINGS", "X": "ENDED"}
    return [names[code] for code in codes]


@pytest.mark.parametrize(
    "codes, expected",
    [
        # Reg 57(2)(b)(i): the three months begin with the last day of the
        # period that would have been the old award's last. The new award can
        # start in the third period after it, not the fourth.
        ("PEEEPP", [200, 0, 0, 0, 200, 200]),
        ("PEEEEP", [200, 0, 0, 0, 0, 0]),
        # Any other ending is final.
        ("PXPPPP", [200, 0, 0, 0, 0, 0]),
        ("PEXPPP", [200, 0, 0, 0, 0, 0]),
        # Reg 57(1)(b) and (2)(b)(ii): no award at first, because of earnings.
        ("EEEPPP", [0, 0, 0, 200, 200, 200]),
        ("EEEEPP", [0] * 6),
        ("EPEEEP", [0, 200, 0, 0, 0, 200]),
    ],
)
def test_a_later_award(codes, expected):
    assert follow(family(award_status=status(*codes))) == expected


def test_a_new_award_is_compared_with_the_old_ones_last_period():
    # Rent rises £30 while no award runs: 200 - 30 = 170.
    spec = family(
        periods=4,
        award_status=status(*"PEEP"),
        standard_allowance=[400, -1, -1, 400],
        housing_costs_element=[500, 0, 0, 530],
    )
    assert follow(spec) == [200, 0, 0, 170]


def test_low_earnings_before_and_after_a_gap():
    # Earnings that end an award break the run of low earnings.
    spec = family(
        periods=6,
        administrative_earnings_threshold=952,
        earned_income=[952, 0, 0, 5_000, 0, 0],
        award_status=status(*"PPPEPP"),
    )
    assert follow(spec) == [200, 200, 200, 0, 200, 200]


@pytest.mark.parametrize("country", NATIONS)
def test_capital_disregard_lasts_twelve_assessment_periods(country):
    # £20,500 - £16,000 = £4,500, in periods 1 to 12 and not in period 13.
    spec = family(
        "2025-04-17",
        14,
        country=country,
        qualifying=False,
        migration={"from_tax_credits": True, "capital": 20_500},
        capital=20_500,
    )
    assert follow(spec, variable=DISREGARD) == [4_500] * 12 + [0, 0]
    assert follow(spec) == [0] * 14


def test_months_without_an_award_do_not_use_up_the_disregard():
    spec = family(
        "2025-04-17",
        15,
        migration={"from_tax_credits": True, "capital": 20_500},
        capital=20_500,
        award_status=status(*"PPEEPPPPPPPPPPP"),
    )
    expected = [4_500] * 2 + [0] * 2 + [4_500] * 10 + [0]
    assert follow(spec, variable=DISREGARD) == expected


@pytest.mark.parametrize(
    "migration, capital, expected",
    [
        # Capital must exceed £16,000 on the migration day.
        ({"from_tax_credits": True, "capital": 16_000}, 20_000, [0] * 4),
        ({"from_tax_credits": True, "capital": 16_000.01}, 20_000, [4_000] * 4),
        ({"from_tax_credits": True}, 20_000, [0] * 4),
        ({"from_tax_credits": True, "capital": -20_000}, 20_000, [0] * 4),
        ({"from_tax_credits": False, "capital": 20_000}, 20_000, [0] * 4),
        # A period at £16,000 ends it for later ones; a penny more does not.
        (
            {"from_tax_credits": True, "capital": 20_000},
            [20_000, 16_000, 20_000, 20_000],
            [4_000, 0, 0, 0],
        ),
        (
            {"from_tax_credits": True, "capital": 20_000},
            [20_000, 16_000.01, 20_000, 20_000],
            [4_000, 0.01, 4_000, 4_000],
        ),
        # No amount for a period gives nothing from then on.
        (
            {"from_tax_credits": True, "capital": 20_000},
            [20_000, -1, 20_000, 20_000],
            [4_000, 0, 0, 0],
        ),
    ],
)
def test_capital_limits(migration, capital, expected):
    spec = family(periods=4, migration=migration, capital=capital)
    assert follow(spec, variable=DISREGARD) == expected


def test_low_earnings_end_the_capital_disregard():
    spec = family(
        administrative_earnings_threshold=952,
        earned_income=[952, 0, 0, 0, 0, 0],
        migration={"from_tax_credits": True, "capital": 20_000},
        capital=20_000,
    )
    assert follow(spec, variable=DISREGARD) == [4_000] * 4 + [0, 0]


@pytest.mark.parametrize(
    "facts, expected",
    [
        # No standard allowance at first, or later.
        ({"standard_allowance": [-1, 400, 400, 400]}, [200, 0, 0, 0]),
        ({"standard_allowance": [400, 400, -1, 400]}, [200, 200, 0, 0]),
        # Earnings are unknown in the first period.
        ({"earned_income": [-1, 0, 0, 0]}, [200, 0, 0, 0]),
        # They reached the threshold, and are then unknown.
        (
            {
                "earned_income": [952, 952, -1, 952],
                "administrative_earnings_threshold": 952,
            },
            [200, 200, 200, 0],
        ),
        # They did not reach it, so later ones don't matter.
        (
            {
                "earned_income": [900, -1, -1, -1],
                "administrative_earnings_threshold": 952,
            },
            [200] * 4,
        ),
        # Earnings with no threshold to compare them with.
        ({"earned_income": 900}, [200, 0, 0, 0]),
        # Negative amounts count as nil.
        ({"housing_costs_element": [0, -50, 0, 0]}, [200] * 4),
    ],
)
def test_a_missing_fact_gives_nothing_from_then_on(facts, expected):
    assert follow(family(periods=4, **facts)) == expected


def test_off_by_default():
    sim = Simulation(
        situation={
            "people": {"adult": {"age": {"2025": 40}}},
            "households": {"home": {"members": ["adult"]}},
        }
    )
    for year in range(2015, 2031):
        for variable in (ELEMENT, DISREGARD):
            for month in ("01", "12"):
                assert sim.calculate(variable, f"{year}-{month}")[0] == 0
    # The facts without a qualifying claim give nothing.
    assert follow(family(qualifying=False)) == [0] * 6


def test_no_protection_before_part_4_began():
    # Part 4 started on 24 July 2019.
    for start, amount in (("2019-07-23", 0), ("2019-07-24", 200)):
        spec = family(
            start,
            2,
            migration={"from_tax_credits": True, "capital": 20_000},
            capital=20_000,
        )
        assert follow(spec) == [amount] * 2
        assert follow(spec, variable=DISREGARD) == [amount * 20] * 2


def test_periods_that_start_on_the_31st():
    # A first period on 31 March gives one on 30 April, before 1 June, and one
    # on 31 May. Rent that returns on 31 May counts only for its rise, £0.
    spec = family("2025-03-31", 3, housing_costs_element=[150, 0, 150])
    assert follow(spec) == [200, 200, 200]
    # From 31 December to 28 February.
    spec = family("2024-12-31", 3, standard_allowance=[400, 400, 407])
    assert follow(spec) == [200, 200, 193]


def test_families_do_not_affect_each_other():
    start = "2025-04-17"
    families = [
        family(start, 6),
        family(
            start, 6, country="NORTHERN_IRELAND", housing_costs_element=[0] + [50] * 5
        ),
        family(start, 6, qualifying=False),
        family("2025-06-02", 4, legacy=500, standard_allowance=[400, 410, 410, 410]),
        family(start, 6, legacy=400),
        family(start, 6, adults=2, children=2, child_amount=[0] + [60] * 5),
        family(start, 6, country="UNKNOWN"),
    ]
    alone = [
        [float(simulate(f).calculate(ELEMENT, m)[0]) for m in months(start, 6)]
        for f in families
    ]
    together = simulate(*families)
    for i, month in enumerate(months(start, 6)):
        np.testing.assert_allclose(
            together.calculate(ELEMENT, month), [row[i] for row in alone]
        )
    np.testing.assert_allclose(
        together.calculate(ELEMENT, "2025-07"), [200, 150, 0, 90, 0, 140, 0]
    )


def test_order_of_requests_does_not_matter():
    spec = family(housing_costs_element=[0, 10, 20, 30, 40, 50])
    forwards = follow(spec)
    sim = simulate(spec)
    backwards = [
        round(float(sim.calculate(ELEMENT, month)[0]), 2)
        for month in reversed(months("2025-04-17", 6))
    ]
    assert forwards == backwards[::-1] == [200, 190, 180, 170, 160, 150]
    assert sim.calculate(ELEMENT, "2025")[0] == pytest.approx(1_050)


def test_annual_universal_credit_is_unchanged():
    spec = family(
        periods=9,
        migration={"from_tax_credits": True, "capital": 20_000},
        capital=20_000,
    )
    plain = simulate({**spec, "unit": {}, "monthly": {}})
    protected = simulate(spec)
    for name in ("uc_maximum_amount", "uc_assessable_capital", "universal_credit"):
        assert protected.calculate(name, 2025)[0] == plain.calculate(name, 2025)[0]


def test_a_reform_changes_the_limits():
    root = "gov.dwp.universal_credit.transitional_protection"
    window = "2015-01-01.2035-12-31"
    spec = family(
        administrative_earnings_threshold=952,
        earned_income=[952, 0, 0, 0, 0, 0],
        migration={"from_tax_credits": True, "capital": 20_000},
        capital=20_000,
    )
    reform = {
        f"{root}.low_earnings.consecutive_assessment_periods": {window: 1},
        f"{root}.capital_disregard.threshold": {window: 18_000},
    }
    assert follow(spec, reform=reform) == [200, 200, 0, 0, 0, 0]
    disregarded = follow(spec, variable=DISREGARD, reform=reform)
    assert disregarded == [2_000, 2_000, 0, 0, 0, 0]
    # Six assessment periods instead of twelve.
    spec = family(
        "2025-04-17",
        8,
        migration={"from_tax_credits": True, "capital": 20_000},
        capital=20_000,
    )
    reform = {f"{root}.capital_disregard.maximum_assessment_periods": {window: 6}}
    assert follow(spec, variable=DISREGARD, reform=reform) == [4_000] * 6 + [0] * 2
