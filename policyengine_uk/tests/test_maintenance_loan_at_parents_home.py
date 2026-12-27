"""Student Support Regulations 2011, regs 80A, 80B, 90 and Schedule 4."""

import pytest

from policyengine_uk import Simulation

HOME = "LIVING_WITH_PARENTS"
ARRANGEMENT = "maintenance_loan_living_arrangement"
INCOME = "maintenance_loan_household_income"


def person(age, pay=0, **inputs):
    return {
        key: {2024: value}
        for key, value in dict(age=age, employment_income=pay, **inputs).items()
    }


def family(*units, region="NORTH_WEST", tenure=None):
    people = {name: data for unit in units for name, data in unit.items()}
    home = {"members": list(people), "region": {2024: region}}
    # The input-frame round trip needs numeric identifiers for each entity.
    for index, data in enumerate(people.values(), 1):
        data["person_id"] = {2024: index}
    home["household_id"] = {2024: 1}
    if tenure:
        home["tenure_type"] = {2024: tenure}
    return Simulation(
        situation={
            "people": people,
            "benunits": {
                str(i): {"members": list(unit), "benunit_id": {2024: i}}
                for i, unit in enumerate(units, 1)
            },
            "households": {"home": home},
        }
    )


def both_parents(pay=0, **inputs):
    return dict(
        father=person(48, 30_000),
        mother=person(46, 20_000),
        student=person(19, pay, in_HE=True, **inputs),
    )


def test_a_student_in_one_family_with_both_parents_gets_the_at_home_rate():
    sim = family(both_parents())
    # £8,610 less one pound for each complete £6.91 over £25,000.
    assert sim.calculate("maintenance_loan", 2024)[2] == 4_993


def test_separate_family():
    parents = both_parents()
    student = parents.pop("student")
    assert (
        family(parents, dict(student=student)).calculate("maintenance_loan", 2024)[2]
        == 4_993
    )


@pytest.mark.parametrize(
    "tenure", ["OWNED_OUTRIGHT", "RENT_PRIVATELY", "RENT_FROM_COUNCIL"]
)
@pytest.mark.parametrize("age", [50, 55, 56, 60])
@pytest.mark.parametrize("entered", [False, True])
def test_parent_on_45000(age, tenure, entered):
    sim = family(
        dict(parent=person(age, 45_000)),
        dict(
            student=person(20, in_HE=True, **({ARRANGEMENT: HOME} if entered else {}))
        ),
        tenure=tenure,
    )
    # One older adult in a private let may be a flatmate, so that needs an entry.
    counted = entered or tenure != "RENT_PRIVATELY"
    assert sim.calculate(INCOME, 2024)[1] == (45_000 if counted else 0)
    # 8,610 - floor(20,000 / 6.91)
    assert sim.calculate("maintenance_loan", 2024)[1] == (5_716 if counted else 10_227)


@pytest.mark.parametrize("entered", [False, True])
def test_lone_mother(entered):
    sim = family(
        dict(grandmother=person(48, 45_000)),
        dict(
            student=person(
                20,
                in_HE=True,
                is_parent=True,
                **({ARRANGEMENT: HOME} if entered else {}),
            ),
            child=person(1),
        ),
    )
    assert sim.calculate(INCOME, 2024)[1] == 0
    assert sim.calculate("maintenance_loan", 2024)[1] == 10_158


@pytest.mark.parametrize("age,expected", [(24, 5716), (25, 8610)])
def test_independence(age, expected):
    sim = family(
        dict(parent=person(65, 45_000)),
        dict(student=person(age, in_HE=True, maintenance_loan_living_arrangement=HOME)),
    )
    assert sim.calculate("maintenance_loan", 2024)[1] == expected


def test_student_couple_alone():
    sim = family(dict(first=person(22, in_HE=True), second=person(23, in_HE=True)))
    assert sim.calculate("maintenance_loan", 2024).tolist() == [10_227, 10_227]


def test_entry_for_only_one_student():
    sim = family(
        dict(parent=person(60, 45_000)),
        dict(first=person(20, in_HE=True, maintenance_loan_living_arrangement=HOME)),
        dict(second=person(21, in_HE=True)),
        tenure="RENT_PRIVATELY",
    )
    # The other student is the parent's child without income: 45,000 - 1,130.
    # 8,610 - floor(18,870 / 6.91)
    assert sim.calculate(INCOME, 2024).tolist()[1:] == [43_870, 0]
    assert sim.calculate("maintenance_loan", 2024).tolist()[1:] == [5_880, 10_227]


@pytest.mark.parametrize(
    "older,younger,expected",
    [(60, 50, 0), (70, 60, 0), (60, 34, 50_000), (60, 35, 0)],
)
# At a 15-year gap the second family makes the parent ambiguous.
def test_only_one_eligible_family(older, younger, expected):
    sim = family(
        dict(first=person(older, 50_000)),
        dict(second=person(younger, 45_000)),
        dict(student=person(20, in_HE=True, maintenance_loan_living_arrangement=HOME)),
        tenure="RENT_PRIVATELY",
    )
    assert sim.calculate(INCOME, 2024)[2] == pytest.approx(expected, abs=0.01)
    assert sim.calculate("maintenance_loan", 2024)[2] == pytest.approx(
        4993 if expected else 8610, abs=0.01
    )


def test_shared_rental():
    sim = family(
        dict(first=person(32, 45_000)),
        dict(second=person(28)),
        dict(student=person(20, in_HE=True)),
        tenure="RENT_PRIVATELY",
    )
    assert sim.calculate("maintenance_loan", 2024)[2] == 10_227


@pytest.mark.parametrize("region", ["SCOTLAND", "WALES", "NORTHERN_IRELAND"])
def test_other_nations(region):
    sim = family(both_parents(), region=region)
    assert sim.calculate("maintenance_loan", 2024)[2] == 0


@pytest.mark.parametrize(
    "pay,inputs,expected",
    [
        (0, {}, 4993),
        # Paragraph 4(1)(a) leaves out the pay: £50,000, as without any.
        (1, {}, 4993),
        (8_000, {}, 4993),
        (11_000, {}, 4993),
        # Profits count: £58,000 is 4,775 complete steps of £6.91.
        (0, {"self_employment_income": 8_000}, 8_610 - 4_775),
        (0, {"trading_loss": 8_000}, 4993),
        (8_000, {INCOME: 50_000}, 4993),
    ],
)
def test_student_earnings(pay, inputs, expected):
    sim = family(both_parents(pay, **inputs))
    assert sim.calculate("maintenance_loan", 2024)[2] == expected


@pytest.mark.parametrize("pay", [1, 8000])
def test_entered_home_with_pay(pay):
    sim = family(
        dict(parent=person(60, 45_000)),
        dict(
            student=person(
                20, pay, in_HE=True, maintenance_loan_living_arrangement=HOME
            )
        ),
    )
    assert sim.calculate(INCOME, 2024)[1] == 45_000
    # 8,610 - floor(20,000 / 6.91)
    assert sim.calculate("maintenance_loan", 2024)[1] == 5_716


def test_stored_entry():
    sim = family(
        dict(parent=person(60, 45_000)),
        dict(student=person(20, in_HE=True, maintenance_loan_living_arrangement=HOME)),
        tenure="RENT_PRIVATELY",
    )
    saved = sim.to_input_dataframe()
    saved.attrs["policyengine_uk.data_year"] = 2024
    for copy in (sim.clone(), sim.get_branch("child"), Simulation(dataset=saved), sim):
        assert copy.calculate(INCOME, 2024)[1] == 45_000
        assert copy.calculate(INCOME, 2025)[1] == 0


@pytest.mark.parametrize("couple", [False, True])
def test_rented_home_with_the_student_in_the_family(couple):
    members = both_parents()
    if not couple:
        members = dict(parent=person(48, 50_000), student=members["student"])
    sim = family(members, tenure="RENT_PRIVATELY")
    # The model reads a member of 19 who is 29 years younger as the child, as it
    # does for Universal Credit. £50,000 once: 8,610 - floor(25,000 / 6.91).
    assert sim.calculate("maintenance_loan", 2024)[-1] == pytest.approx(4993, abs=0.01)


def test_explicit_roles_distinguish_lone_parent_from_partner():
    sim = family(
        dict(
            parent=person(48, 50000, is_claimant_or_partner=True),
            student=person(19, in_HE=True, is_claimant_or_partner=False),
        ),
        tenure="RENT_PRIVATELY",
    )
    assert sim.calculate("maintenance_loan", 2024)[1] == pytest.approx(4993, abs=0.01)


def test_entered_parent_income_reduces_travel_grant():
    sim = family(
        dict(parent=person(60, 45000)),
        dict(
            student=person(
                20,
                in_HE=True,
                maintenance_loan_living_arrangement=HOME,
                travel_grant_abroad_placement=True,
                travel_grant_eligible_expenses=3000,
            )
        ),
    )
    assert sim.calculate("travel_grant", 2024)[1] == pytest.approx(
        2697 - 5204 / 8.73, abs=0.01
    )


def test_partner_in_parents_home():
    sim = family(
        dict(parent=person(60, 45_000)),
        dict(
            student=person(20, in_HE=True, maintenance_loan_living_arrangement=HOME),
            partner=person(22, 15_000),
        ),
    )
    assert sim.calculate(INCOME, 2024)[1] == 15_000
    assert sim.calculate("maintenance_loan", 2024)[1] == 8610


def test_shared_income_for_grants():
    sim = family(
        dict(parent=person(60, 45_000)),
        dict(student=person(20, in_HE=True, maintenance_loan_living_arrangement=HOME)),
    )
    # Regulation 47 counts the income of dependants, and not of parents.
    for grant, income in (
        ("travel_grant", 45_000),
        ("adult_dependants_grant", 0),
        ("childcare_grant", 0),
        ("parents_learning_allowance", 0),
    ):
        assert sim.calculate(f"{grant}_household_income", 2024)[1] == income


@pytest.mark.parametrize("entered", [False, True])
@pytest.mark.parametrize(
    "pay,children,sibling,pension",
    [
        (26000, 1, 0, 0),
        (27000, 2, 0, 0),
        (50000, 5, 0, 0),
        (25000, 0, 3000, 0),
        (50000, 0, 3000, 0),
        (50000, 0, 8000, 0),
        (50000, 0, 0, 0),
        (28000, 0, 0, 2500),
        (50000, 0, 0, 8000),
        (50000, 2, 8000, 2500),
    ],
)
def test_parent_residual_income(entered, pay, children, sibling, pension):
    partner_pay = 0 if entered else 20_000
    parents = dict(
        parent=person(48, pay - partner_pay, personal_pension_contributions=pension)
    )
    if partner_pay:
        parents["partner"] = person(46, partner_pay)
    parents.update({f"child{i}": person(10 - i) for i in range(children)})
    if sibling:
        parents["sibling"] = person(17 if pay == 25000 else 18, sibling)
    student = dict(
        student=person(20, in_HE=True, **({ARRANGEMENT: HOME} if entered else {}))
    )
    sim = (
        family(parents, student, tenure="RENT_PRIVATELY")
        if entered
        else family(parents | student)
    )
    # Schedule 4 paras 3 and 5. The 17-year-old is also a dependant.
    income = pay - pension - 1130 * (children + (pay == 25000))
    loan = max(3790, 8610 - max(0, income - 25000) * 100 // 691)
    assert sim.calculate("maintenance_loan", 2024)[-1] == pytest.approx(loan, abs=0.01)
    assert sim.calculate(INCOME, 2024)[-1] == pytest.approx(income, abs=0.01)


@pytest.mark.parametrize(
    "age,baby,loan",
    # From 25, or with a baby, the parents' income doesn't count: the home maximum.
    [(24, False, 4993), (25, False, 8610), (26, False, 8610), (20, True, 10158)],
)
def test_independent_student_in_the_parents_family_gets_the_home_maximum(
    age, baby, loan
):
    members = both_parents()
    members["student"] = person(age, in_HE=True, is_parent=baby)
    if baby:
        members["baby"] = person(0)
        for name, data in members.items():
            data["is_claimant_or_partner"] = {2024: name in ("father", "mother")}
    sim = family(members)
    assert sim.calculate("maintenance_loan", 2024)[2] == pytest.approx(loan, abs=0.01)


@pytest.mark.parametrize("grandparents", [False, True])
def test_two_possible_parent_units_keep_main(grandparents):
    first = (
        dict(grandfather=person(72, 30000), grandmother=person(70, 20000))
        if grandparents
        else dict(brother=person(36, 45000))
    )
    sim = family(
        first,
        dict(mother=person(45 if grandparents else 60, 20000)),
        dict(student=person(20, in_HE=True, maintenance_loan_living_arrangement=HOME)),
        tenure="RENT_PRIVATELY",
    )
    assert sim.calculate("maintenance_loan", 2024)[-1] == pytest.approx(8610, abs=0.01)


def test_two_adults_22_years_apart_are_parent_and_child():
    sim = family(
        dict(partner=person(46, 45000), student=person(24, in_HE=True)),
        tenure="RENT_PRIVATELY",
    )
    # is_claimant_or_partner reads them so. 8,610 - floor(20,000 / 6.91).
    assert sim.calculate("maintenance_loan", 2024)[1] == pytest.approx(5716, abs=0.01)


@pytest.mark.parametrize("roles,loan", [((True, True), 7304), ((True, False), 5716)])
def test_entered_roles_tell_a_partner_from_a_child(roles, loan):
    sim = family(
        dict(
            older=person(46, 45000, is_claimant_or_partner=roles[0]),
            student=person(24, in_HE=True, is_claimant_or_partner=roles[1]),
        ),
        tenure="RENT_PRIVATELY",
    )
    # A partner: 10,227 - floor(20,000 / 6.84).
    assert sim.calculate("maintenance_loan", 2024)[1] == loan


def test_three_students_keep_main():
    sim = family({str(age): person(age, in_HE=True) for age in (22, 21, 20)})
    assert sim.calculate("maintenance_loan", 2024)[2] == pytest.approx(10227, abs=0.01)


@pytest.mark.parametrize("year", [2028, 2029, 2030])
@pytest.mark.parametrize("loss", [0, 2000])
def test_parent_taxable_income_before_general_loss_relief(year, loss):
    # Schedule 4 para 1(o) uses Step 1 income. The entered pay is
    # already the reference year's pay, before any projected pay change.
    sim = Simulation(
        situation={
            "people": {
                "parent": {
                    "age": {year: 48},
                    "employment_income": {year: 38000},
                    "trading_loss": {year: loss},
                    "personal_pension_contributions": {year: 8000},
                },
                "partner": {"age": {year: 46}, "employment_income": {year: 19000}},
                "sibling": {"age": {year: 18}, "employment_income": {year: 3000}},
                "student": {
                    "age": {year: 20},
                    "in_HE": {year: True},
                    "maintenance_loan_entitled_to_benefits": {year: True},
                },
            },
            "benunits": {
                "family": {"members": ["parent", "partner", "sibling", "student"]}
            },
            "households": {
                "home": {
                    "members": ["parent", "partner", "sibling", "student"],
                    "region": {year: "NORTH_WEST"},
                }
            },
        }
    )
    # 2026/27 special support rates projected forward.
    loan = 10757 - 17875000 // 4088 - 612500 // 654
    assert sim.calculate("maintenance_loan", year)[3] == pytest.approx(loan, abs=0.01)
    assert sim.calculate(INCOME, year)[3] == pytest.approx(49000, abs=0.01)


def loan_and_income(*units, tenure=None):
    """Of the person listed last."""
    sim = family(*units, tenure=tenure)
    return [sim.calculate(key, 2024)[-1] for key in ("maintenance_loan", INCOME)]


@pytest.mark.parametrize("tenure", [None, "RENT_PRIVATELY", "RENT_FROM_COUNCIL"])
@pytest.mark.parametrize("pay", [0, 8_000, 40_000])
def test_two_parents_in_a_family_of_their_own(tenure, pay):
    parents = both_parents(pay)
    student = parents.pop("student")
    # 8,610 - floor(25,000 / 6.91). Two parents are no flatmates.
    assert loan_and_income(parents, dict(student=student), tenure=tenure) == [
        4_993,
        50_000,
    ]


@pytest.mark.parametrize(
    "gap,found", [(14, False), (15, True), (50, True), (51, False)]
)
def test_age_range_of_a_parent_in_another_family(gap, found):
    # Rented from the council, so main's older estimate finds nobody.
    result = loan_and_income(
        dict(parent=person(20 + gap, 45_000)),
        dict(student=person(20, in_HE=True)),
        tenure="RENT_FROM_COUNCIL",
    )
    assert result == ([5_716, 45_000] if found else [10_227, 0])


def test_grandparents_do_not_hide_the_parents():
    parents = both_parents()
    student = parents.pop("student")
    assert loan_and_income(
        dict(grandmother=person(75, 9_000)), parents, dict(student=student)
    ) == [4_993, 50_000]


def test_a_working_sister_of_31_is_not_the_parent():
    # By her pay of £20,000 the loan was the full £8,610.
    assert loan_and_income(
        dict(mother=person(50, 45_000)),
        dict(sister=person(31, 20_000)),
        dict(student=person(20, 10_000, in_HE=True)),
    ) == [5_716, 45_000]


@pytest.mark.parametrize(
    "mother,loan,income",
    [
        # Once for a student and once at most: 26,000 - 1,130.
        (person(48, 26_000, in_HE=True), 8_610, 24_870),
        (person(48, 26_000, in_HE=False), 8_610 - 144, 26_000),
        # An income below £1,130 goes to nothing and no lower.
        (person(48, 1_000, in_HE=True), 8_610, 0),
    ],
)
@pytest.mark.parametrize("apart", [True, False])
def test_a_parent_who_studies(mother, loan, income, apart):
    # Schedule 4 paragraph 5(2)(c).
    mother = dict(mother=mother)
    student = dict(student=person(20, in_HE=True))
    units = [mother, student] if apart else [mother | student]
    assert loan_and_income(*units) == [loan, income]


@pytest.mark.parametrize(
    "partner,loan,income",
    [
        # Each once: 8,610 - floor((50,000 - 1,130 - 25,000) / 6.91).
        (dict(in_HE=True), 8_610 - 3_454, 48_870),
        (dict(), 4_993, 50_000),
    ],
)
def test_a_parents_partner_who_studies(partner, loan, income):
    # Schedule 4 paragraph 7(1)(c).
    parents = dict(mother=person(48, 30_000), stepfather=person(46, 20_000, **partner))
    student = dict(student=person(20, in_HE=True))
    assert loan_and_income(parents, student) == [loan, income]


def test_two_students_in_one_family():
    # Each is the other's dependent sister: 50,000 - 1,130. Their pay is out.
    members = both_parents(8_000)
    members["sister"] = person(21, 6_000, in_HE=True)
    sim = family(members)
    assert sim.calculate(INCOME, 2024).tolist()[2:] == [48_870, 48_870]
    # 8,610 - floor(23,870 / 6.91)
    assert sim.calculate("maintenance_loan", 2024).tolist()[2:] == [5_156, 5_156]


@pytest.mark.parametrize("pay", [0, 30_000])
@pytest.mark.parametrize("tenure", ["OWNED_OUTRIGHT", "RENT_FROM_COUNCIL"])
def test_a_student_of_26_with_older_parents(pay, tenure):
    parents = dict(father=person(66, 30_000), mother=person(64, 20_000))
    student = dict(student=person(26, pay, in_HE=True))
    assert loan_and_income(parents, student, tenure=tenure) == [8_610, 0]


@pytest.mark.parametrize("age,loan", [(24, 8_610), (25, 10_227)])
def test_a_couple_with_an_older_adult_in_the_home(age, loan):
    # A young couple lives with parents. An older one may house a parent.
    couple = dict(partner=person(25), student=person(age, in_HE=True))
    assert loan_and_income(dict(mother=person(50, 45_000)), couple) == [loan, 0]


@pytest.mark.parametrize("tenure", [None, "OWNED_OUTRIGHT"])
@pytest.mark.parametrize("rent,loan", [(0, 4_993), (6_000, 10_227)])
def test_a_landlord_is_no_parent(rent, loan, tenure):
    landlords = both_parents()
    del landlords["student"]
    student = person(19, in_HE=True, rent_paid_as_lodger=rent)
    assert loan_and_income(landlords, dict(student=student), tenure=tenure) == [
        loan,
        0 if rent else 50_000,
    ]


def test_a_student_entered_as_head_keeps_the_away_rate():
    sim = family(
        dict(older=person(48, 45_000, is_household_head=False)),
        dict(student=person(20, in_HE=True, is_household_head=True)),
    )
    assert sim.calculate("maintenance_loan", 2024)[1] == 10_227


def test_a_lone_mother_in_one_family_with_her_mother():
    # The grandmother isn't flagged as a parent, so she is no partner.
    members = dict(
        grandmother=person(48, 20_000),
        baby=person(1),
        student=person(20, 8_000, in_HE=True, is_parent=True),
    )
    assert loan_and_income(members) == [10_158, 0]


LOAN_ENTRY = dict(maintenance_loan_eligible=True)
PLACEMENT = dict(
    travel_grant_abroad_placement=True, travel_grant_eligible_expenses=3000
)


@pytest.mark.parametrize("apart", [False, True])
@pytest.mark.parametrize(
    "age,inputs,loan,income",
    [
        # in_HE is the usual entry.
        (20, dict(in_HE=True), 4_993, 50_000),
        # Without it the rate for living away stays unless the home is entered:
        # 10,227 - floor(25,000 / 6.84).
        (20, LOAN_ENTRY, 6_573, 50_000),
        (20, dict(**LOAN_ENTRY, **{ARRANGEMENT: HOME}), 4_993, 50_000),
        # Independent from 25.
        (26, LOAN_ENTRY, 10_227, 0),
    ],
)
def test_every_entry_for_a_student_counts_the_parents(age, inputs, loan, income, apart):
    parents = both_parents()
    del parents["student"]
    student = dict(student=person(age, **inputs))
    units = [parents, student] if apart else [parents | student]
    assert loan_and_income(*units) == [loan, income]


@pytest.mark.parametrize("apart", [False, True])
def test_a_travel_grant_placement_counts_the_parents(apart):
    parents = both_parents()
    del parents["student"]
    student = dict(student=person(20, **PLACEMENT))
    sim = family(*([parents, student] if apart else [parents | student]))
    assert sim.calculate(INCOME, 2024)[2] == 50_000
    # £3,000 less £303, less £1 for each £8.73 over £39,796.
    assert sim.calculate("travel_grant", 2024)[2] == pytest.approx(
        2697 - 10204 / 8.73, abs=0.01
    )
