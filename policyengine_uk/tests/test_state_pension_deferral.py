"""Annual awards for synthetic pensioners claiming after deferral."""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.utils.exact_parts import exact_from_parts


def pensioner(weekly, weeks=None, age=68):
    person = {"age": {2026: age}, "state_pension_reported": {2026: weekly * 52}}
    if weeks is not None:
        person["state_pension_weeks_deferred"] = {2026: weeks}
    return Simulation(
        situation={
            "people": {"p": person},
            "benunits": {"b": {"members": ["p"]}},
            "households": {"h": {"members": ["p"]}},
        }
    )


def test_new_state_pension_put_off_for_52_weeks():
    # £241.30 × 52 / 900 = £13.94177… a week.
    sim = pensioner(241.30, 52)
    assert sim.calculate("state_pension_deferral_increase", 2026)[0] == pytest.approx(
        13.94 * 52
    )
    assert sim.calculate("state_pension", 2026)[0] == pytest.approx(255.24 * 52)


@pytest.mark.parametrize(
    "age,weekly,weeks,extra",
    [
        (68, 200, -1, 0),
        (68, 200, 0, 0),
        (68, 200, 8, 0),
        (68, 200, 9, 2),
        (68, 250, 9, 2.50),  # Includes protected payment.
        (78, 150, 4, 0),
        (78, 150, 5, 1.50),
        (78, 150, 52, 15.60),  # 52 six-day periods, Sundays excluded.
        (78, 181, 5, 0),  # 5 × 36p falls short of £1.81.
        (78, 181, 6, 2.16),
        (78, 182.50, 5, 1.85),  # 36.5p rounds up per increment.
        (82, 200.25, 5, 2),  # Include additional pension, exclude age addition.
        (68, 255.24, None, 0),  # Report already includes the increase.
    ],
)
def test_deferral_award(age, weekly, weeks, extra):
    sim = pensioner(weekly, weeks, age)
    assert sim.calculate("state_pension_deferral_increase", 2026)[0] == pytest.approx(
        extra * 52
    )
    assert sim.calculate("state_pension", 2026)[0] == pytest.approx(
        (weekly + extra) * 52
    )


def test_pension_credit_counts_the_increase_once():
    # £150 + 1% is below both the tax allowance and £238 guarantee.
    sim = pensioner(150, 9)
    assert sim.calculate("pension_credit_income", 2026)[0] == pytest.approx(151.50 * 52)
    assert sim.calculate("pension_credit_entitlement", 2026)[0] == pytest.approx(
        (238 - 151.50) * 52
    )


def test_weeks_carry_forward_without_later_inputs():
    sim = pensioner(241.30, 52)
    for year in (2027, 2028):
        assert sim.calculate("state_pension_weeks_deferred", year)[0] == 52
        assert sim.calculate("state_pension", year)[0] == pytest.approx(
            12_547.60 + 13.94 * 52, abs=0.005
        )


@pytest.mark.parametrize("reset", [False, True])
def test_later_report_including_deferral_needs_explicit_zero(reset):
    sim = pensioner(241.30, 52)
    sim.set_input("state_pension_reported", 2027, [13_670.65])
    if reset:
        sim.set_input("state_pension_weeks_deferred", 2027, [0])

    # Without a reset, £262.90 × 52 / 900 rounds to another £15.19 a week.
    extra = 0 if reset else 15.19 * 52
    assert sim.calculate("state_pension_deferral_increase", 2027)[0] == pytest.approx(
        extra, abs=0.005
    )
    assert sim.calculate("state_pension", 2027)[0] == pytest.approx(
        13_670.65 + extra, abs=0.005
    )


def pensioners(year, *people):
    """The pension of each (age, weekly pension, weeks) in one simulation."""
    names = [f"p{i}" for i in range(len(people))]
    simulation = Simulation(
        situation={
            "people": {
                name: {
                    "age": {year: age},
                    "state_pension_reported": {year: weekly * 52},
                    "state_pension_weeks_deferred": {year: weeks},
                }
                for name, (age, weekly, weeks) in zip(names, people)
            },
            "benunits": {f"b{name}": {"members": [name]} for name in names},
            "households": {f"h{name}": {"members": [name]} for name in names},
        }
    )
    return list(simulation.calculate("state_pension", year) / 52)


@pytest.mark.parametrize(
    "year,weekly,weeks,extra",
    [
        # 1/7 of 1% for six days before 6 April 2005, and at least 1% in all.
        (2004, 105, 6, 0),  # 6 x 15p = 90p, short of £1.05.
        (2004, 104.99, 7, 1.05),  # 7 x 15p, over £1.0499.
        (2004, 105, 7, 1.05),
        (2004, 105.01, 7, 0),  # £1.05 is short of £1.0501.
        (2004, 100, 52, 7.28),  # 52 x 14p.
        # 1/5 of 1% from that day, which the year 2005-06 starts on.
        (2005, 100, 4, 0),
        (2005, 100, 5, 1),
        (2014, 149.99, 5, 1.50),  # 5 x 30p, over £1.4999.
        (2014, 150, 5, 1.50),
        (2014, 150.01, 5, 0),  # £1.50 is short of £1.5001.
        (2014, 100, 6, 1.20),
        (2015, 100, 6, 1.20),
    ],
)
def test_award_before_the_new_state_pension(year, weekly, weeks, extra):
    # The neighbour put nothing off and keeps £200.
    assert pensioners(year, (72, weekly, weeks), (70, 200, 0)) == pytest.approx(
        [weekly + extra, 200], abs=0.0001
    )


@pytest.mark.parametrize("year", range(2002, 2017))
def test_weeks_entered_stop_no_year(year):
    pension, neighbour = pensioners(year, (72, 100, 52), (70, 200, 0))
    assert pension == pytest.approx(107.28 if year < 2005 else 110.40)
    assert neighbour == 200


def test_new_state_pension_entered_before_it_began():
    # There was no new State Pension in 2014, so no rate for putting it off.
    simulation = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {2014: 70},
                    "state_pension_type": {2014: "NEW"},
                    "basic_state_pension": {2014: 0},
                    "new_state_pension": {2014: 5_200},
                    "additional_state_pension": {2014: 0},
                    "state_pension_weeks_deferred": {2014: 52},
                }
            },
            "benunits": {"b": {"members": ["p"]}},
            "households": {"h": {"members": ["p"]}},
        }
    )
    assert simulation.calculate("state_pension", 2014)[0] == 5_200


def test_weeks_left_out_for_one_person_are_zero():
    simulation = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {2026: 70},
                    "state_pension_weeks_deferred": {2026: 52, 2027: 0},
                },
                "b": {
                    "age": {2026: 70},
                    "state_pension_weeks_deferred": {2026: 52},
                },
            },
            "benunits": {"b": {"members": ["a", "b"]}},
            "households": {"h": {"members": ["a", "b"]}},
        }
    )
    weeks = simulation.calculate("state_pension_weeks_deferred", 2027)
    assert list(weeks) == [0, 0]


def test_exact_total_has_the_increase():
    # £241.30 + £13.94 = £255.24 a week, £13,272.48 a year.
    simulation = pensioner(241.30, 52)
    total = exact_from_parts(simulation.persons, "state_pension", 2026)
    assert total[0] == 13_272.48


@pytest.mark.parametrize(
    "age,inputs,expected",
    [
        (80, {"state_pension_deferral_increase": 300}, 1_508.40),
        (79, {"state_pension_deferral_increase": 300}, 1_495.40),
        (80, {"state_pension_weeks_deferred": 50}, 1_548.40),
        (80, {"state_pension_weeks_deferred": 0}, 1_808.40),
        (80, {"state_pension_deferral_increase": 1_808.39}, 0.01),
        (80, {"state_pension_deferral_increase": 1_808.40}, 0),
        (80, {"state_pension_deferral_increase": 1_808.41}, 0),
    ],
)
def test_carer_after_deferral(age, inputs, expected):
    # £86.45 × 52 less £2,700 and the increase (£5 × 52 for 50 weeks).
    # SI 1979/597 reg 4(3) excludes exactly £13 from age 80.
    sim = pensioner(2_700 / 52, age=age)
    for name, value in dict(
        care_hours=35, would_claim_carers_allowance=True, **inputs
    ).items():
        sim.set_input(name, 2026, [value])
    assert sim.calculate("carers_allowance", 2026)[0] == pytest.approx(
        expected, abs=0.01
    )


@pytest.mark.parametrize("age", [79, 80])
@pytest.mark.parametrize(
    "region,benefit,expected",
    [
        # £86.45 x 52 less £30 x 52 of basic pension and its £3 x 52 of the
        # £5 increase. The £2 of the £20 additional pension doesn't count.
        ("LONDON", "carers_allowance", 2_779.40),
        # SSI 2023/302 reg 16 leaves out the additional pension alone.
        ("SCOTLAND", "carer_support_payment", 2_675.40),
    ],
)
def test_carer_with_an_additional_pension(age, region, benefit, expected):
    if region == "SCOTLAND" and age == 80:
        expected -= 0.25 * 52  # The age addition counts in Scotland.
    person = dict(
        age=age,
        care_hours=35,
        would_claim_carers_allowance=True,
        basic_state_pension=1_560,
        additional_state_pension=1_040,
        state_pension_weeks_deferred=50,
    )
    assert benefit_of(person, region, benefit) == pytest.approx(expected, abs=0.01)


def benefit_of(person, region, benefit):
    sim = Simulation(
        situation={
            "people": {"p": {name: {2026: value} for name, value in person.items()}},
            "benunits": {"b": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "region": {2026: region}}},
        }
    )
    return sim.calculate(benefit, 2026)[0]


@pytest.mark.parametrize(
    "region,benefit,expected",
    [
        # £4,495.40 less £30 x 52 and its £3 x 52 of the £5 increase.
        ("LONDON", "carers_allowance", 2_779.40),
        # £4,495.40 less £30, £5 and the 25p age addition, x 52.
        ("SCOTLAND", "carer_support_payment", 2_662.40),
    ],
)
def test_carer_with_an_entered_split(region, benefit, expected):
    # £50 a week and the age addition, reported as one amount. The split says
    # that £20 of it is additional pension.
    person = dict(
        age=85,
        care_hours=35,
        would_claim_carers_allowance=True,
        state_pension_reported=2_613,
        state_pension_flat_share=30 / 184.9,
        state_pension_addon_weekly_base=20,
        state_pension_split_type="BASIC",
        state_pension_weeks_deferred=50,
    )
    assert benefit_of(person, region, benefit) == pytest.approx(expected, abs=0.01)
