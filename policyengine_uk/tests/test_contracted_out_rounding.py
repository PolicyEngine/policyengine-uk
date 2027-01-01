"""SI 2001/1004 regulations 8, 11, 12 and 100 on 6 April 2015."""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_contracted_out_ni import simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


@pytest.mark.parametrize(
    "pay, director, expected",
    [
        # Case 1 subtracts the unreduced charge from £3,237.65.
        # Monthly £2.9484 less £2.94798, annual £35.3808.
        (8_358.84, False, 3_202.2692),
        # Annual £35.4432 less £35.43904.
        (8_355.36, True, 3_202.2068),
        (8_355.35, True, 3_202.2080),
        # Contribution and rebate are rounded together here. HMRC's manual
        # rounds each apart in its examples: then this row and £8,359.44 are nil.
        (8_355.37, True, 3_441.5500),  # £0.00522 remains.
        # £696.61 and £696.62 leave £0.00466 and £0.00572 per month.
        (8_359.32, False, 3_202.2116),
        (8_359.44, False, 3_441.5500),
        # No unreduced charge until pay exceeds £672 monthly or £8,060 yearly.
        (671.99 * 12, False, 3_441.5500),
        (672 * 12, False, 3_441.5500),
        (672.01 * 12, False, 3_237.6356),
        (8_059.99, True, 3_441.5500),
        (8_060, True, 3_441.5500),
        (8_060.01, True, 3_237.6488),
    ],
)
def test_nil_after_rebate(pay, director, expected):
    sim = simulation(pay, director=director, profits=60_000)
    sim.set_input("ni_class_2", 2015, [0])
    sim.set_input("ni_class_1_employee", 2015, [0])
    assert sim.calculate("ni_class_4", 2015)[0] == pytest.approx(expected, abs=0.001)


def test_six_months_before_pension_age():
    sim = simulation(8_358.84, age=65, profits=60_000)
    sim.set_input("date_of_birth", 2015, [19501006])
    sim.set_input("is_male", 2015, [True])
    sim.set_input("ni_class_2", 2015, [0])
    sim.set_input("ni_class_1_employee", 2015, [0])
    # April to September only, £3,237.65 less 6 × £2.9484.
    assert sim.calculate("ni_class_4", 2015)[0] == pytest.approx(3219.9596, abs=0.001)


@pytest.mark.parametrize("reverse", [False, True])
def test_monthly_halfpenny(reverse):
    # Put the tie on a whole penny of pay with a reformed primary rate.
    # £25 × 11.836% less £211 × 1.4% = £0.005, disregarded.
    # One penny either side changes the difference by £0.0010436.
    cases = [
        ("below", 696.99, 3_202.1562),
        ("tie", 697, 3_202.1420),
        ("above", 697.01, 3_441.5500),
    ]
    if reverse:
        cases.reverse()
    people = {
        name: {
            "age": {2015: 40},
            "employment_income": {2015: monthly * 12},
            "self_employment_income": {2015: 60_000},
            "is_full_year_category_a_director": {2015: False},
            "is_in_contracted_out_pension_scheme": {2015: True},
            "ni_class_2": {2015: 0},
            "ni_class_1_employee": {2015: 0},
        }
        for name, monthly, _ in cases
    }
    groups = {"pair": {"members": ["tie", "above"]}, "other": {"members": ["below"]}}
    sim = Simulation(
        situation={"people": people, "benunits": groups, "households": groups},
        reform={
            "gov.hmrc.national_insurance.class_1.employee_scale[1].rate": {
                "2015": 0.11836
            }
        },
    )
    assert sim.calculate("ni_class_4", 2015) == pytest.approx(
        [expected for _, _, expected in cases], abs=0.001
    )
