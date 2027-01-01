"""Education (Student Support) Regulations 2011, Schedule 4 paras 3, 9 and 10."""

import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def students(year, first, second, other=None, separate=False, married=None, child=None):
    people = {}
    units = {"partners": {"members": ["a", "b"]}}
    if married is not None:
        units["partners"]["is_married"] = {year: married}
    homes = {"home": {"members": ["a", "b"], "region": {year: "LONDON"}}}
    members = {"a": first, "b": second}
    if other:
        members["c"] = other
        units["other"] = {"members": ["c"]}
        if separate:
            homes["other"] = {"members": ["c"], "region": {year: "LONDON"}}
        else:
            homes["home"]["members"].append("c")
    if child:
        members["d"] = {"maintenance_loan_in_higher_education": False, **child}
        units["partners"]["members"].append("d")
        homes["home"]["members"].append("d")
    for name, facts in members.items():
        values = {"age": 30, "maintenance_loan_in_higher_education": True, **facts}
        people[name] = {key: {year: value} for key, value in values.items()}
    return Simulation(
        situation={"people": people, "benunits": units, "households": homes}
    )


TRAVEL = {
    "travel_grant_abroad_placement": True,
    "travel_grant_eligible_expenses": 8_000,
}


@pytest.mark.parametrize(
    "income, award", [(94_009.30, 1_487), (50_000, 6_529), (100_000, 1_487)]
)
def test_partner_without_award(income, award):
    # £7,697 less 6,210 (capped) or 1,168 complete steps, with no division.
    first = dict(
        TRAVEL,
        age=61,
        maintenance_loan_eligible=True,
        employment_income_before_lsr=income + 1_130,
        travel_grant_income_assessed_support=True,
    )
    second = dict(
        age=62, maintenance_loan_eligible=False, employment_income_before_lsr=income
    )
    assert students(2024, first, second).calculate("travel_grant", 2024)[0] == award


@pytest.mark.parametrize(
    "income, independent, award",
    [
        (94_009.30, False, 1_487),
        (50_000, False, 6_529),
        (94_009.30, True, 4_592),
        (50_000, True, 7_113),
    ],
)
def test_student_parents(income, independent, award):
    # Only the independent twin leaves the parents sharing 6,210 or 1,168.
    first = dict(TRAVEL, age=50, dividend_income=income)
    second = dict(age=49, dividend_income=1_130)
    child = dict(age=20, maintenance_loan_self_supported=independent)
    sim = students(2024, first, second, child)
    assert sim.calculate("travel_grant", 2024)[0] == award


@pytest.mark.parametrize(
    "year, income, award",
    [
        (2016, 50_000, 1_620),  # 2,757 - 1,137
        (2016, 87_933.22, 0),  # 5,366 complete steps exhaust 2,757
        (2017, 50_000, 1_666),  # 2,834 - 1,168
        (2024, 50_000, 2_270),  # 3,438 - 1,168
    ],
)
def test_dependant_without_award(year, income, award):
    first = dict(
        maintenance_loan_eligible=True,
        dividend_income=income,
        adult_dependants_grant_adult_receives_student_finance=False,
    )
    sim = students(year, first, {"maintenance_loan_eligible": False})
    assert sim.calculate("adult_dependants_grant", year)[0] == award


def test_eligibility_entered_for_another_household():
    partner = {"maintenance_loan_household_income": 50_000}
    other = {"maintenance_loan_eligible": False}
    sim = students(2024, {**TRAVEL, **partner}, partner, other, separate=True)
    assert sim.calculate("student_support_contribution", 2024)[0] == 584
    assert sim.calculate("travel_grant", 2024)[0] == 7_113


def test_traveller_without_loan_and_unequal_assessment():
    # SI 2011/1986 Schedule 4 paragraphs 9 and 10. Even a penny apart,
    # £8,000 - £303 - 1,168 / 2 = £7,113.
    for income, award in [(50_000, 7_113), (50_000.01, 7_113)]:
        first = dict(TRAVEL, travel_grant_household_income=50_000)
        second = dict(
            maintenance_loan_eligible=True, travel_grant_household_income=income
        )
        sim = students(2024, first, second)
        assert sim.calculate("travel_grant", 2024)[0] == award


@pytest.mark.parametrize(
    "year, married, total",
    [
        (2015, True, 5_260),
        (2016, True, 5_260),
        (2024, True, 5_257),
        (2024, None, 5_257),
        (2024, False, 5_120),
    ],
)
def test_under_25_partners(year, married, total):
    # £1,204 contains 134 or 137 steps. An unmarried pair pays twice at 24.
    partner = dict(
        TRAVEL,
        age=24,
        travel_grant_eligible_expenses=3_000,
        travel_grant_household_income=41_000,
    )
    sim = students(year, partner, partner, married=married)
    assert sim.calculate("travel_grant", year).tolist() == [total / 2] * 2


@pytest.mark.parametrize("income", [120_000, 150_000])
def test_continuing_course_couple(income):
    # £8,000 - £303 - £6,210 / 2 for each partner.
    partner = dict(TRAVEL, travel_grant_household_income=income)
    sim = students(2027, partner, partner)
    assert sim.calculate("travel_grant", 2027).tolist() == [4_592, 4_592]


def test_one_student_with_an_adult_dependant():
    # £2,757 - floor((£64,000 - £39,796) / £8.97) = £59.
    first = {"dividend_income": 64_000}
    sim = students(2016, first, {"maintenance_loan_in_higher_education": False})
    assert sim.calculate("adult_dependants_grant", 2016)[0] == 59


def test_parents_without_a_loan_share_the_contribution():
    # £60,000 - £1,130 - £39,796 holds 2,184 steps of £8.73. £1,963 - 1,092.
    first = dict(
        age=40, is_parent=True, maintenance_loan_eligible=False, dividend_income=60_000
    )
    second = dict(age=38, is_parent=True, maintenance_loan_eligible=False)
    sim = students(2024, first, second, married=True, child={"age": 8})
    assert sim.calculate("student_support_contribution", 2024)[0] == 1_092
    assert sim.calculate("parents_learning_allowance", 2024)[0] == 871
    # Sch 4 para 10 counts both qualifiers even when only one claims.
    second["would_claim_parents_learning_allowance"] = False
    sim = students(2024, first, second, married=True, child={"age": 8})
    assert sim.calculate("student_support_contribution", 2024)[0] == 1_092
    assert sim.calculate("parents_learning_allowance", 2024)[:2].tolist() == [871, 0]


@pytest.mark.parametrize(
    "year, income, spouse, steps, allowance",
    [
        # £41,000 - £1,130 - £39,796 holds 8 steps of £8.73.
        (2024, 41_000, 15_000, 8, 1_955),
        # £50,000 - £1,130 - £39,796 holds 1,011 steps of £8.97.
        (2016, 50_000, 1_130, 1_011, 562),
    ],
)
def test_student_childs_parents_are_assessed_alone(
    year, income, spouse, steps, allowance
):
    # Paragraph 3(4) leaves the spouse's income out, so nothing is shared.
    first = dict(TRAVEL, age=50, is_parent=True, dividend_income=income)
    second = dict(age=49, is_parent=True, employment_income_before_lsr=spouse)
    sim = students(year, first, second, {"age": 20}, married=True, child={"age": 10})
    assert sim.calculate("student_support_contribution", year)[0] == steps
    assert sim.calculate("parents_learning_allowance", year)[0] == allowance
    # Reg 103(c), (e). The allowance absorbs all the steps in both years.
    assert sim.calculate("travel_grant", year)[0] == 7_697


def test_another_homes_entry_does_not_hide_the_student_child():
    # Assessed alone, less £1,130 for the child who depends on them:
    # £50,000 - £1,130 - £39,796 holds 1,039 steps of £8.73.
    first = dict(TRAVEL, age=50, is_parent=True, dividend_income=50_000)
    second = dict(TRAVEL, age=49, is_parent=True, employment_income_before_lsr=15_000)
    child = {"age": 20, "maintenance_loan_in_higher_education": True}
    stranger = {"age": 30, "maintenance_loan_eligible": False}
    for other in (None, stranger):
        sim = students(2024, first, second, other, separate=True, child=child)
        awards = sim.calculate("travel_grant", 2024)
        assert sim.calculate("student_support_contribution", 2024)[0] == 1_039
        # SI 2011/1986 reg 42(1)(c) excludes the student. Reg 103 applies
        # the Schedule 4 paragraphs 9 and 10 amount to travel. £7,697 - £1,039 = £6,658.
        assert awards[:2].tolist() == [6_658, 7_697]


def test_the_partners_share_comes_off_as_it_was_added():
    # Neither parent can have a loan, so the household income counts the
    # spouse's £1,130 in full. £41,000 - £1,130 - £39,796 holds 8 steps.
    first = dict(
        age=50, is_parent=True, maintenance_loan_eligible=False, dividend_income=41_000
    )
    second = dict(
        TRAVEL,
        age=49,
        is_parent=True,
        maintenance_loan_eligible=False,
        employment_income_before_lsr=1_130,
    )
    child = {"age": 10, "maintenance_loan_eligible": False}
    student = {"age": 20, "maintenance_loan_eligible": True}
    sim = students(2024, first, second, student, married=True, child=child)
    assert sim.calculate("student_support_contribution", 2024)[0] == 8
    assert sim.calculate("parents_learning_allowance", 2024)[0] == 1_955


@pytest.mark.parametrize(
    "lodger, award",
    [
        # SI 2011/1986 Schedule 4 paragraphs 9 and 10. The lodger's parents
        # live elsewhere. £50,000 - £39,796 holds 1,168 steps of £8.73.
        # Two qualify, so 1,168 / 2 = 584. £8,000 - £303 - £584 = £7,113.
        (
            {
                "maintenance_loan_living_arrangement": "AWAY_IN_LONDON",
                "maintenance_loan_sponsor_income": 25_000,
            },
            7_113,
        ),
        # SI 2011/1986 Schedule 4 paragraphs 9 and 10. Even with zero parental
        # income elsewhere, £50,000 - £39,796 holds 1,168 steps of £8.73.
        # Two qualify, so 1,168 / 2 = 584. £8,000 - £303 - £584 = £7,113.
        (
            {
                "maintenance_loan_living_arrangement": "AWAY_IN_LONDON",
                "maintenance_loan_sponsor_income": 0,
            },
            7_113,
        ),
        # Their own child: paragraph 3(4) leaves the spouse's income out.
        ({"maintenance_loan_living_arrangement": "LIVING_WITH_PARENTS"}, 7_697),
        # Their own child, with the couple's £51,130 - £1,130 entered.
        (
            {
                "maintenance_loan_living_arrangement": "LIVING_WITH_PARENTS",
                "maintenance_loan_sponsor_income": 50_000,
            },
            7_697,
        ),
        # A form's defaults: no parents' income, away outside London.
        (
            {
                "maintenance_loan_living_arrangement": "AWAY_OUTSIDE_LONDON",
                "maintenance_loan_sponsor_income": 0,
            },
            7_697,
        ),
        # A form sends nothing as zero.
        (
            {
                "maintenance_loan_living_arrangement": "LIVING_WITH_PARENTS",
                "maintenance_loan_sponsor_income": 0,
            },
            7_697,
        ),
    ],
)
def test_a_student_lodger_is_not_the_couples_child(lodger, award):
    away = {"maintenance_loan_living_arrangement": "AWAY_IN_LONDON"}
    first = dict(TRAVEL, **away, age=50, maintenance_loan_eligible=False)
    second = dict(
        TRAVEL,
        **away,
        age=49,
        maintenance_loan_eligible=True,
        employment_income_before_lsr=51_130,
    )
    other = dict(age=20, maintenance_loan_eligible=True, **lodger)
    sim = students(2024, first, second, other, married=True)
    assert sim.calculate("travel_grant", 2024)[0] == award


@pytest.mark.parametrize("own_family", [False, True])
def test_parents_of_a_child_whose_income_is_entered_are_assessed_alone(own_family):
    # £50,000 - £39,796 holds 1,168 steps of £8.73, or 1,039 with £1,130 off
    # for the child in the family. The spouse's £1,130 holds none. The entry is
    # £50,000 + £1,130 less £1,130 for each student parent.
    first = dict(TRAVEL, age=50, is_parent=own_family, dividend_income=50_000)
    second = dict(TRAVEL, age=49, is_parent=own_family, dividend_income=1_130)
    child = {
        "age": 20,
        "maintenance_loan_in_higher_education": True,
        "maintenance_loan_living_arrangement": "LIVING_WITH_PARENTS",
        "maintenance_loan_sponsor_income": 48_870,
    }
    for person in (first, second, child):
        person["maintenance_loan_eligible"] = True
    place = {"child": child} if own_family else {"other": child}
    sim = students(2024, first, second, married=True, **place)
    contribution = 1_039 if own_family else 1_168
    assert sim.calculate("student_support_contribution", 2024)[0] == contribution
    # SI 2011/1986 reg 42(1)(c) excludes the student in either family.
    # Reg 103 applies the Schedule 4 paragraphs 9 and 10 amount to travel.
    # £7,697 - £1,039 = £6,658 or £7,697 - £1,168 = £6,529.
    due = 6_658 if own_family else 6_529
    assert sim.calculate("travel_grant", 2024)[:2].tolist() == [due, 7_697]


def test_an_entered_household_income_stays_as_it_is():
    # £50,000 - £39,796 holds 1,168 steps, whatever the spouse earns.
    first = dict(
        TRAVEL, age=50, is_parent=True, maintenance_loan_household_income=50_000
    )
    second = dict(age=49, is_parent=True, employment_income_before_lsr=15_000)
    sim = students(2024, first, second, {"age": 20}, married=True, child={"age": 10})
    assert sim.calculate("student_support_contribution", 2024)[0] == 1_168
    # Reg 103(c), (e). £1,168 is less than £1,963 - £50.
    assert sim.calculate("travel_grant", 2024)[0] == 7_697
