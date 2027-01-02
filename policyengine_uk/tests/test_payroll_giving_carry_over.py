import pytest

from policyengine_uk import Simulation


def donor(pay, **facts):
    return {
        "age": {2024: 35},
        "employment_income": {2024: 60_000, 2025: pay},
        "payroll_giving": {2024: 35_000},
        **facts,
    }


def simulate(**people):
    members = list(people)
    return Simulation(
        situation={
            "people": people,
            "benunits": {"family": {"members": members}},
            "households": {"home": {"members": members}},
        }
    )


def test_no_pay_no_add_back():
    sim = simulate(person=donor(0))
    # No pay to withhold from, so ITA 2007 s.24A(8) adds back nothing.
    assert sim.calculate("adjusted_total_income", 2025)[0] == 0


def test_less_pay_than_last_years_gift():
    sim = simulate(person=donor(10_000))
    assert sim.calculate("adjusted_total_income", 2025)[0] == pytest.approx(
        10_000, abs=0.01
    )


@pytest.mark.parametrize(
    "pay, allowed", [(999.99, 999.99), (1_000, 1_000), (1_000.01, 1_000)]
)
def test_pay_limit(pay, allowed):
    sim = simulate(person=donor(pay, payroll_giving={2024: 1_000}))
    assert sim.calculate("employment_deductions", 2025)[0] == pytest.approx(
        allowed, abs=0.001
    )


def test_zero_ends_giving_even_when_pay_returns():
    sim = simulate(
        person=donor(
            0,
            employment_income={2024: 60_000, 2025: 0, 2026: 60_000},
            payroll_giving={2024: 35_000, 2025: 0},
            statutory_sick_pay={2025: 0},
            statutory_maternity_pay_received={2025: 0},
            statutory_paternity_pay_received={2025: 0},
        )
    )
    assert sim.calculate("employment_deductions", 2025)[0] == 0
    assert sim.calculate("employment_deductions", 2026)[0] == 0


def test_current_entry_is_taken_as_given():
    sim = simulate(person=donor(0, payroll_giving={2025: 250}))
    assert sim.calculate("employment_deductions", 2025)[0] == 250


@pytest.mark.parametrize("reverse", [False, True])
def test_each_donor_has_their_own_pay_limit(reverse):
    couple = {
        "first": donor(0, statutory_maternity_pay_received={2025: 600}),
        "second": donor(400, statutory_paternity_pay_received={2025: 300}),
    }
    if reverse:
        couple = dict(reversed(couple.items()))
    people = {**couple, "other": donor(0, statutory_sick_pay={2025: 800})}
    groups = {"pair": {"members": list(couple)}, "single": {"members": ["other"]}}
    sim = Simulation(
        situation={"people": people, "benunits": groups, "households": groups}
    )
    amounts = sim.calculate("employment_deductions", 2025)
    assert dict(zip(people, amounts)) == {"first": 600, "second": 700, "other": 800}


@pytest.mark.parametrize("gift", [0, 250])
@pytest.mark.parametrize("reverse", [False, True])
def test_another_households_gift_leaves_the_limit(gift, reverse):
    people = {
        "first": donor(
            0,
            payroll_giving={2024: 10_000},
            benefits_in_kind={2025: 5_000},
            private_pension_income={2025: 108_000},
        ),
        "other": donor(30_000, payroll_giving={2025: gift}),
    }
    if reverse:
        people = dict(reversed(people.items()))
    groups = {f"home_{name}": {"members": [name]} for name in people}
    sim = Simulation(
        situation={"people": people, "benunits": groups, "households": groups}
    )
    deductions = dict(zip(people, sim.calculate("employment_deductions", 2025)))
    assert deductions == {"first": 0, "other": gift}
    # No pay, so no gift. Income is £113,000 and the allowance £12,570 - £6,500:
    # £37,700 at 20% and £69,230 at 40%.
    tax = dict(zip(people, sim.calculate("income_tax", 2025)))
    assert tax["first"] == pytest.approx(35_232.0000, abs=0.001)


def test_net_earnings_entered_with_their_gift():
    person = {
        "age": {2024: 35},
        "taxable_employment_income": {2024: 300_000, 2025: 300_000},
        "payroll_giving": {2024: 35_000, 2025: 35_000},
        "trading_loss": {2025: 100_000},
    }
    # ITA 2007 s.24A: 25% of £335,000 is £83,750. Income of £216,250 pays
    # £7,540 + 40% of £87,440 + 45% of £91,110.
    assert simulate(person=person).calculate("income_tax", 2025)[0] == pytest.approx(
        83_515.5000, abs=0.001
    )


def test_pay_limit_does_not_reduce_later_gifts():
    sim = simulate(
        person=donor(0, employment_income={2024: 60_000, 2025: 0, 2026: 60_000})
    )
    assert sim.calculate("employment_deductions", 2025)[0] == 0
    assert sim.calculate("employment_deductions", 2026)[0] == 35_000


def test_gift_cannot_come_from_a_company_car_or_trade():
    sim = simulate(
        person={
            "age": {2024: 35},
            "employment_income": {2023: 60_000, 2024: 0},
            "payroll_giving": {2023: 35_000},
            "benefits_in_kind": {2024: 500},
            "self_employment_income": {2024: 2_000},
        }
    )
    assert sim.calculate("taxable_employment_income", 2024)[0] == 500
    assert sim.calculate("tax_credits_current_year_income", 2024)[0] == 2_000
    assert sim.calculate("uc_individual_earned_income_before_mif", 2024)[0] == 2_000


def test_giving_all_pay_leaves_exactly_zero_for_uc():
    # A projected wage can include fractions of a penny. Adding £858
    # crosses £4,096, where the stored sum loses a bit of precision.
    sim = simulate(person=donor(3_388 + 1 / 4096, statutory_sick_pay={2025: 858}))
    assert sim.calculate("uc_gross_employed_earnings", 2025)[0] == 0


def test_pay_limit_before_labour_supply_parameters():
    sim = simulate(
        person={
            "employment_income": {2011: 60_000, 2012: 500, 2013: 0, 2014: 200},
            "payroll_giving": {2011: 35_000},
            "statutory_sick_pay": {2014: 50},
        }
    )
    for year, expected in [(2012, 500), (2013, 0), (2014, 250)]:
        assert sim.calculate("employment_deductions", year)[0] == expected
