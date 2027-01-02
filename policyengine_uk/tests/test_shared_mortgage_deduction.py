import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
LOAN = "support_for_mortgage_interest_loan"
DEDUCTION = "support_for_mortgage_interest_non_dependant_deductions"
TRAINEE = {
    "age": 25,
    "is_in_full_time_education": True,
    "current_education": "NOT_IN_EDUCATION",
    "weekly_hours": 35,
    "employment_income": 600 * 52,
}


def homes(adults, capital=100_000, costs=150, override=-1):
    people, families, households = {}, {}, {}
    for i, group in enumerate([adults, [{"age": 25}]]):
        owner = {"age": 70, "state_pension": 200 * 52}
        names = []
        for j, facts in enumerate([owner, *group]):
            name = f"person{i}_{j}"
            names.append(name)
            people[name] = {key: {2026: value} for key, value in facts.items()}
            families[name] = {
                "members": [name],
                "claims_all_entitled_benefits": {2026: j == 0},
                "pension_credit_eligible_housing_costs": {
                    2026: (150 if i else costs) * 52 if not j else 0
                },
                LOAN + "_capital": {2026: capital if not (i or j) else 0},
                "support_for_mortgage_interest_higher_limit_override": {
                    2026: override if not (i or j) else -1
                },
            }
        households[str(i)] = {
            "members": names,
            "region": {2026: "LONDON"},
            "tenure_type": {2026: "OWNED_OUTRIGHT" if i else "OWNED_WITH_MORTGAGE"},
        }
    return Simulation(
        situation={"people": people, "benunits": families, "households": households}
    )


@pytest.mark.parametrize(
    "adults, share, credit, loan",
    [
        # Reg 14. £20.40 × 3660 / (3660 + 7800) gives £6.52 a week.
        ([{"age": 25}], 6.5200, 174.1200, 63.8646),
        # £600 in the £485-605 band gives £119.85, of which £38.28 on SMI.
        ([TRAINEE], 38.2800, 106.4300, 32.1046),
        # Divide the total £140.25 once, giving £44.79 rather than £44.80.
        ([TRAINEE, {"age": 25}], 44.7900, 92.5400, 25.5946),
        ([{"age": 25}, TRAINEE], 44.7900, 92.5400, 25.5946),
    ],
)
def test_one_deduction(adults, share, credit, loan):
    sim = homes(adults)
    pc = sim.calculate("pension_credit", 2026) / 52
    assert pc[len(adults) + 1] == pytest.approx(167.6000, abs=0.001)
    assert pc[0] == pytest.approx(credit, abs=0.001)
    assert sim.calculate(DEDUCTION, 2026)[0] / 52 == pytest.approx(share, abs=0.001)
    assert sim.calculate(LOAN, 2026)[0] / 52 == pytest.approx(loan, abs=0.001)


@pytest.mark.parametrize(
    "leave, costs, credit",
    [
        # As before the split, not the law: #4137. £238 - £200 + costs - £20.40,
        # where the costs less the lowest deduction don't fall below nil. The
        # £119.85 or £131.45 for the work is more than the loan of £70.38.
        ({"statutory_sick_pay": 120}, 10, 38.0000),
        ({"statutory_sick_pay": 739.50}, 30, 47.6000),
        ({"statutory_maternity_pay": 9286.40}, 150, 167.6000),
        ({"jsa_income_reported": 200}, 150, 167.6000),
        ({"income_support_reported": 200}, 150, 167.6000),
    ],
)
def test_no_split_beside_work_for_part_of_the_year(leave, costs, credit):
    worker = {
        "age": 30,
        "employment_income": 500 * 52,
        "weekly_hours": 37,
        "current_education": "NOT_IN_EDUCATION",
        "is_in_full_time_education": False,
        **leave,
    }
    sim = homes([worker], costs=costs)
    assert sim.calculate("pension_credit", 2026)[0] / 52 == pytest.approx(
        credit, abs=0.001
    )
    assert sim.calculate(LOAN, 2026)[0] == 0


@pytest.mark.parametrize("hours, split", [(15.99, True), (16, False), (16.01, False)])
def test_split_ends_at_sixteen_hours(hours, split):
    worker = {
        "age": 30,
        "employment_income": 500 * 52,
        "weekly_hours": hours,
        "current_education": "NOT_IN_EDUCATION",
        "is_in_full_time_education": False,
        "statutory_sick_pay": 120,
    }
    sim = homes([worker])
    # Under 16 hours reg 14 gives £6.52 of £20.40 to the loan, as without work.
    credit, loan = (174.1200, 63.8646) if split else (167.6000, 0.0000)
    assert sim.calculate("pension_credit", 2026)[0] / 52 == pytest.approx(
        credit, abs=0.001
    )
    assert sim.calculate(LOAN, 2026)[0] / 52 == pytest.approx(loan, abs=0.001)


def test_an_entered_deduction_in_a_year_with_several_rates():
    person = {"age": {2023: 70}, "state_pension": {2023: 110 * 52}}
    family = {
        "members": ["owner"],
        "claims_all_entitled_benefits": {2023: True},
        "pension_credit_eligible_housing_costs": {2023: 520},
        LOAN + "_capital": {2023: 100_000},
        DEDUCTION: {2023: 941.20},
    }
    home = {"members": ["owner"], "region": {2023: "LONDON"}}
    sim = Simulation(
        situation={
            "people": {"owner": person},
            "benunits": {"family": family},
            "households": {"home": home},
        }
    )
    # 2.09% for 34 days, 2.65% for 215 and 3.16% for 117 of 366: £2,761.01.
    assert sim.calculate(LOAN, 2023)[0] == pytest.approx(1819.8100, abs=0.001)


@pytest.mark.parametrize("offset", [-0.01, 0, 0.01])
@pytest.mark.parametrize(
    "limit, override, share",
    [(100_000, -1, 6.5200), (200_000, 1, 9.8800)],
)
def test_capital_limit(limit, override, share, offset):
    # Reg 11 caps the debt before reg 14. One penny of capital changes
    # neither weekly share (£20.40 × interest / (interest + £7,800)).
    sim = homes([{"age": 25}], capital=limit + offset, override=override)
    assert sim.calculate(DEDUCTION, 2026)[0] / 52 == pytest.approx(share, abs=0.001)


@pytest.mark.parametrize("amount", [-0.01, 0, 0.01])
def test_near_zero(amount):
    # A penny of debt produces less than half a penny of annual interest.
    sim = homes([{"age": 25}], capital=amount)
    assert sim.calculate(LOAN, 2026)[0] == 0
    assert sim.calculate("pension_credit", 2026)[0] / 52 == pytest.approx(
        167.6000, abs=0.001
    )
    # At a penny of weekly costs the loan still bears £20.40 to the penny.
    sim = homes([{"age": 25}], costs=amount)
    assert sim.calculate(DEDUCTION, 2026)[0] / 52 == pytest.approx(20.4000, abs=0.001)


@pytest.mark.parametrize("employer, expected", [(True, 188.0000), (False, 123.6500)])
def test_college_course(employer, expected):
    student = {
        "age": 19,
        "current_education": "POST_SECONDARY",
        "is_in_full_time_education": True,
        "age_started_or_accepted_current_education_or_training": 18,
        "weekly_hours": 20,
        "employment_income": 300 * 52,
    }
    if employer:
        # Child Benefit (General) Regulations 2006 reg 3(2)(a).
        student["is_qualifying_young_person_for_child_benefit"] = False
    sim = homes([student], capital=0)
    # £238 - £200 + £150, less £64.35 only for the qualifying pupil.
    assert sim.calculate("pension_credit", 2026)[0] / 52 == pytest.approx(
        expected, abs=0.001
    )
