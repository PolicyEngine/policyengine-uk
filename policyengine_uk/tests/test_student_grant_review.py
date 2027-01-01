"""Student Support Regulations 2011, regulations 42 and 45–47."""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_grants_for_dependants_income import simulate

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

DEPENDENT = "is_dependent_child_for_student_support"
STUDENT = dict(
    age=35,
    is_parent=True,
    current_education="TERTIARY",
    childcare_grant_full_time_student=True,
)


def grant(members, **unit):
    sim = simulate(2026, [(members, dict(would_claim_uc=False, **unit), {})])
    return float(sim.calculate("childcare_grant", 2026).sum())


@pytest.mark.parametrize("roles", [False, True])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    "mother, daughter, cost, expected",
    [
        (True, False, 5_200, 4_420.0000),
        (False, True, 5_200, 0.0000),
        (True, True, 5_200, 4_420.0000),
        (True, False, 12_212.05, 10_380.2425),
        (True, False, 20_800, 17_680.0000),
    ],
)
def test_student_generation(roles, reverse, mother, daughter, cost, expected):
    # The baby counts too, so 85% of charges is below the two-child cap.
    members = [
        dict(STUDENT if mother else {}, age=45, is_parent=True),
        dict(age=47, is_parent=True, employment_income=9_000),
        dict(STUDENT if daughter else {}, age=20, is_parent=True),
        dict(age=1),
        dict(age=10, childcare_expenses=cost),
    ]
    if roles:
        for i, member in enumerate(members):
            member["is_claimant_or_partner"] = i < 2
    assert grant(members[::-1] if reverse else members) == pytest.approx(
        expected, abs=0.001
    )


def test_entered_marriage():
    members = [
        dict(STUDENT, age=28),
        dict(age=45, employment_income=9_000),
        dict(age=4),
        dict(age=14, childcare_expenses=5_200),
    ]
    assert grant(members, is_married=True) == pytest.approx(4_420.0000, abs=0.001)


@pytest.mark.parametrize("layout", ["separate", "shared", "two years", "unflagged"])
def test_partial_entry(layout):
    multi = layout in ("two years", "unflagged")
    people = {
        "student": {
            "age": {2026: 35},
            "is_parent": {2026: True},
            "current_education": {2026: "TERTIARY"},
        },
        "placement": {
            "age": {2026: 4},
            "is_looked_after_by_local_authority": {2026: layout != "unflagged"},
            DEPENDENT: {"year:2026:2" if multi else 2026: False},
        },
    }
    units = {"family": {"members": list(people)}}
    if not multi:
        people["other"] = {"age": {2026: 40}, "is_claimant_or_partner": {2026: True}}
        units["other"] = {"members": ["other"]}
    homes = units if layout == "separate" else {"home": {"members": list(people)}}
    households = {k: dict(v, region={2026: "LONDON"}) for k, v in homes.items()}
    sim = Simulation(
        situation=dict(people=people, benunits=units, households=households)
    )
    # A multi-year answer leaves 2026 to the default under regulation 46.
    allowance = 2_024.0000 if layout == "unflagged" else 0.0000
    assert sim.calculate("parents_learning_allowance", 2026).sum() == allowance
    assert sim.calculate("childcare_grant", 2026).sum() == 0.0000


@pytest.mark.parametrize(
    "pay, partner, charge, count, expected",
    [
        # 52 weekly maxima less partner pay above £9,727 or £11,118.
        (600, 19_000, 20_800, 1, 1_107.2400),
        (0, 19_000, 20_800, 1, 1_107.2400),
        (600, 19_000, 5_200, 1, 1_107.2400),
        (10, 28_900, 20_800, 2, 14.4800),
        (600, 9_727, 12_212.05, 1, 10_380.2400),
        (600, 9_727.01, 12_212.05, 1, 10_380.2300),
        (600, 9_727, 20_800, 1, 10_380.2400),
        (600, 9_727.01, 20_800, 1, 10_380.2300),
        # The separate proxy cutoff still counts the student's pay.
        (1_200, 19_000, 20_800, 1, 0.0000),
    ],
)
def test_partner_pay(pay, partner, charge, count, expected):
    members = [
        dict(STUDENT, employment_income=pay),
        dict(age=36, is_parent=True, employment_income=partner),
        *[dict(age=age, childcare_expenses=charge) for age in (4, 6)[:count]],
    ]
    assert grant(members) == pytest.approx(expected, abs=0.001)


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    "income, expected",
    [
        # Reg 47(2AA): a prior-year income below £9,727 takes nothing off.
        (0, 10_380.2400),
        (8_597, 10_380.2400),
        # £8,598 + £1,130 = £9,728 at most, £1 above the limit.
        (8_598, 10_379.2400),
        # £17,870 + £1,130 = £19,000, this year's income.
        (17_870, 1_107.2400),
        (19_000, 1_107.2400),
    ],
)
def test_entered_household_income_limits_partner(income, expected, reverse):
    members = [
        dict(STUDENT, maintenance_loan_household_income=income),
        dict(age=36, is_parent=True, employment_income=19_000),
        dict(age=4, childcare_expenses=20_800),
    ]
    assert grant(members[::-1] if reverse else members) == pytest.approx(
        expected, abs=0.001
    )


@pytest.mark.parametrize("year, pays", [(2016, False), (2018, False), (2019, True)])
def test_working_couple_without_an_award(year, pays):
    members = [
        dict(STUDENT, employment_income=600),
        dict(age=36, is_parent=True, employment_income=19_000),
        dict(age=4, childcare_expenses=5_200),
    ]
    sim = simulate(year, [(members, dict(would_claim_uc=False), {})])
    # By law £0 before 2019: £19,000 takes up the childcare amount (reg 47(1)).
    # From 2019 £169.31 x 52 is used up by £19,000 less the lower limit.
    assert sim.calculate("uc_childcare_element", year)[0] > 0
    p = sim.tax_benefit_system.parameters(year).gov.dfe.childcare_grant
    limit = p.assessed_income.lower_limit.one_child
    left = 8_804.1200 - (19_000 - limit) if pays else 0
    assert sim.calculate("childcare_grant", year).sum() == pytest.approx(
        max(left, 0), abs=0.001
    )


def test_entered_child_under_fifteen_year_gap():
    members = [
        dict(age=50, is_parent=True),
        dict(age=48, is_parent=True),
        dict(STUDENT, age=24),
        dict(age=1),
        dict(age=10, childcare_expenses=20_800, savings_interest_income=100),
    ]
    assert grant(members) == 0.0000
    members[-1][DEPENDENT] = True
    # The omitted baby reads as no. Only one weekly maximum applies.
    assert grant(members) == pytest.approx(10_380.2400, abs=0.001)
    members[-2][DEPENDENT] = True
    assert grant(members) == pytest.approx(17_680.0000, abs=0.001)
    sim = simulate(2026, [(members, {}, {})])
    assert sim.calculate("student_support_dependants_income", 2026)[2] == 0.0000


def test_placement_income_and_partner():
    members = [
        STUDENT,
        dict(age=36, is_parent=True, employment_income=12_000),
        dict(
            age=4,
            is_looked_after_by_local_authority=True,
            savings_interest_income=4_000,
        ),
    ]
    sim = simulate(2026, [(members, {}, {})])
    # £3,545 - (£12,000 - £8,746) / 2, without the placement's interest.
    assert sim.calculate("adult_dependants_grant", 2026)[0] == 1_918.0000
    assert sim.calculate("parents_learning_allowance", 2026)[0] == 0.0000


@pytest.mark.parametrize("year", [2019, 2025, 2026])
def test_balance_and_income_cutoff(year):
    child = dict(age=4, childcare_expenses=20_800)
    partner = dict(age=36, is_parent=True, employment_income=19_000)
    student = dict(STUDENT, childcare_grant_household_income=0)
    # An entered proxy leaves the cap intact. An assessment overrides it.
    assessed = dict(student, childcare_grant_assessed_dependants_income=19_000)
    families = [
        ([parent, partner, child], dict(would_claim_uc=False), {})
        for parent in (student, assessed)
    ]
    sim = simulate(year, families)
    maximum = 8_804.1200 if year == 2019 else 10_380.2400
    assert sim.calculate("childcare_grant", year)[::3].tolist() == pytest.approx(
        [maximum, max(0.0000, maximum - 9_273)], abs=0.001
    )
    # An adult dependant can exhaust the balance even below the proxy cutoff.
    parent = dict(
        STUDENT,
        adult_dependants_grant_has_other_adult_dependant=True,
        adult_dependants_grant_other_adult_income=21_000,
    )
    sim = simulate(year, [([parent, child], dict(would_claim_uc=False), {})])
    assert not sim.calculate("childcare_grant_eligible", year)[0]
    assert sim.calculate("childcare_grant", year)[0] == 0.0000


def test_school_age_parent_and_student_grandmother():
    members = [
        dict(STUDENT, age=45),
        dict(age=47, is_parent=True, employment_income=9_000),
        dict(age=17, is_parent=True, current_education="UPPER_SECONDARY"),
        dict(age=1),
        dict(age=10, childcare_expenses=5_200),
    ]
    assert grant(members) == pytest.approx(4_420.0000, abs=0.001)
