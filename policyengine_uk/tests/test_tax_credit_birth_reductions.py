"""Tax credit periods with supplied amounts and changes to existing charges."""

import pytest

from policyengine_uk.tests.test_tax_credit_births import award

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def children():
    return {
        "older": {"age": 4, "date_of_birth": 20200501},
        "baby": {"age": 0, "date_of_birth": 20241006},
    }


@pytest.mark.parametrize(
    "income,expected",
    [
        (30000, 7471.4500),
        (40000, 3371.4600),
        (45000, 1321.4600),
        (50000, 0.0000),
    ],
)
def test_entered_childcare(income, expected):
    # Entered element: 365 x £16.32 + £3,640 WTC and 730 x £9.47 CTC.
    # Reg 8 Step 4: £7,955 + ceil(£9,596.80 / 41%) = £31,361.83.
    sim = award(children(), hours=35, income=income, WTC_childcare_element=3640)
    assert sim.calculate("tax_credits", 2024)[0] == pytest.approx(expected, abs=0.001)


@pytest.mark.parametrize("income,expected", [(40000, 2883.0000), (50000, 0.0000)])
def test_entered_disability(income, expected):
    # Entered element: £6,913.10 + £4,171.95 less 41% above £19,995.
    sim = award(children(), income=income, CTC_disabled_child_element=4171.95)
    assert sim.calculate("tax_credits", 2024)[0] == pytest.approx(expected, abs=0.001)


@pytest.mark.parametrize("working", [True, False])
def test_facts_exhaust_both_periods(working):
    family = children()
    if working:
        family["older"]["childcare_expenses"] = 5200
    else:
        family["older"]["is_disabled_for_benefits"] = True
    sim = award(family, hours=35 if working else 0, income=50000)
    assert sim.calculate("tax_credits", 2024)[0] == 0


@pytest.mark.parametrize(
    "charge,expected",
    [
        (468, 15491.5500),
        (520, 15673.0600),
    ],
)
def test_existing_charge_at_birth(charge, expected):
    # SI 2002/2005 reg 16: £9 leaves £100/week unchanged. At £10,
    # add ceil(3640 x 183/365) + ceil(4004 x 182/365) to 365 x £32.47.
    family = children()
    family["other"] = {"age": 2, "date_of_birth": 20220602}
    family["older"]["childcare_expenses"] = 5200
    family["baby"]["childcare_expenses"] = charge
    sim = award(family, hours=16, income=6000)
    assert sim.calculate("tax_credits", 2024)[0] == pytest.approx(expected, abs=0.001)


def test_first_small_charge():
    family = children()
    family["baby"]["childcare_expenses"] = 468
    sim = award(family, hours=16, income=6000)
    # £9 x 52 x 70% x 182/365, rounded up to a penny.
    assert sim.calculate("WTC_childcare_element", 2024)[0] == pytest.approx(
        163.3600, abs=0.001
    )


def test_leaver_and_birth():
    family = children()
    family["older"] = {
        "age": 16,
        "date_of_birth": 20080501,
        "current_education": "NOT_IN_EDUCATION",
    }
    # 148 days at £10.97 through August, then 182 at £9.47 from October.
    assert award(family).calculate("tax_credits", 2024)[0] == pytest.approx(
        3347.1000, abs=0.001
    )


@pytest.mark.parametrize("exception,expected", [(False, 5180.0900), (True, 6903.6300)])
def test_multiple_birth_exception(exception, expected):
    # SI 2002/2007 regs 9–10: 365 + 182 days, plus 182 with the exception.
    family = children()
    family["twin"] = dict(
        family["baby"], child_limit_multiple_birth_exception=exception
    )
    assert award(family).calculate("tax_credits", 2024)[0] == pytest.approx(
        expected, abs=0.001
    )


@pytest.mark.parametrize(
    "weekly,expected",
    [
        (9, 3640.0000),
        (9.99, 3640.0000),
        (10, 3640.0000),
        (10.01, 3640.0000),
        (11, 3640.0000),
        (80, 4366.0100),
        (175, 5237.2200),
        (350, 6816.2800),
        (351, 6834.4300),
    ],
)
def test_part_year_spending_is_treated_as_annual(weekly, expected):
    # This records the input convention, not the law's amount.
    # Entering just 26 weeks implies half the weekly cost. Above the
    # change threshold: £1,824.99 + ceil((100 + ceil(weekly / 2))
    # x 52 x 70% x 182/365), rounding the period amount up to pennies.
    family = children()
    family["other"] = {"age": 2, "date_of_birth": 20220602}
    family["older"]["childcare_expenses"] = 5200
    family["baby"]["childcare_expenses"] = weekly * 26
    sim = award(family, hours=16, income=6000)
    assert sim.calculate("WTC_childcare_element", 2024)[0] == pytest.approx(
        expected, abs=0.001
    )


@pytest.mark.parametrize("pay,expected", [(16513, 0.0000), (16509, 26.0000)])
def test_northern_ireland_minimum(pay, expected):
    from policyengine_uk import Simulation
    from policyengine_uk.tests.test_ctc_family_element import child, situation

    # Three days at £9.12 less £1.37 or £1.36. Reg 9 pays from £26.
    facts = situation(
        child(20170403, -1),
        2016,
        {"weekly_hours": 12, "employment_income": pay},
    )
    facts["households"]["home"]["region"] = {2016: "NORTHERN_IRELAND"}
    assert Simulation(situation=facts).calculate("tax_credits", 2016)[0] == expected


def test_independent_worker():
    # Reg 7: 365 x £9.47 + 182 x £6.85 less £1,037.05 and £1,031.38.
    # Reg 8 adds 182 x £9.47.
    sim = award({"baby": children()["baby"]}, hours=30, income=13000)
    assert sim.calculate("tax_credits", 2024)[0] == pytest.approx(4358.3600, abs=0.001)


def test_blind_third_child():
    family = children()
    family["other"] = {"age": 2, "date_of_birth": 20220602}
    family["baby"]["is_blind"] = True
    # Two full-year children plus 182 days of disability at £11.43.
    assert award(family).calculate("tax_credits", 2024)[0] == pytest.approx(
        8993.3600, abs=0.001
    )


def test_capped_care_from_birth():
    family = children()
    family["baby"]["childcare_expenses"] = 11000
    # £4,938.45 + £5,180.09 + 182 x £17.50 less £1,248.44.
    sim = award(family, hours=16, income=11000)
    assert sim.calculate("tax_credits", 2024)[0] == pytest.approx(12055.1000, abs=0.001)


def test_last_day_independent_worker():
    # 365 x £9.47, plus one day at £6.85 and £9.47.
    sim = award({"baby": {"age": -1, "date_of_birth": 20250405}}, hours=30)
    assert sim.calculate("tax_credits", 2024)[0] == pytest.approx(3472.8700, abs=0.001)


def test_threshold_birth():
    # 223 days at £20, with income at the WTC threshold.
    sim = award({"baby": {"age": 0, "date_of_birth": 20160826}}, 2016, 16, 6420)
    assert sim.calculate("tax_credits", 2016)[0] == pytest.approx(4460.0000, abs=0.001)


def test_joint_hours_birth():
    # 201 days at £22.22, less 41% of the apportioned excess over £6,420.
    family = {
        "partner": {"age": 35, "weekly_hours": 16},
        "baby": {"age": 0, "date_of_birth": 20160917},
    }
    sim = award(family, 2016, 16, 11000)
    assert sim.calculate("tax_credits", 2016)[0] == pytest.approx(3432.1500, abs=0.001)


@pytest.mark.parametrize(
    "weekly,twins,joint,expected",
    [
        (175.01, False, False, 1597.2200),
        (300, True, False, 2722.5300),
        (100, False, True, 907.5100),
    ],
)
def test_first_charge_entered_as_26_weeks(weekly, twins, joint, expected):
    # This records the input convention, not the law's amount.
    # £88, £150 and £50 a week respectively x 52 x 70% x 182/365.
    family = children()
    if joint:
        family["partner"] = {"age": 35, "weekly_hours": 16}
    elif twins:
        family["twin"] = dict(family["baby"], child_limit_multiple_birth_exception=True)
        family["twin"]["childcare_expenses"] = weekly * 13
    else:
        family["other"] = {"age": 2, "date_of_birth": 20220602}
    family["baby"]["childcare_expenses"] = weekly * (13 if twins else 26)
    sim = award(family, hours=16, income=6000)
    assert sim.calculate("WTC_childcare_element", 2024)[0] == pytest.approx(
        expected, abs=0.001
    )


@pytest.mark.parametrize("twins", [False, True])
def test_two_older_children_with_new_childcare(twins):
    family = children()
    family["other"] = {"age": 2, "date_of_birth": 20220602}
    if twins:
        family["baby"]["childcare_expenses"] = 150 * 26
        family["twin"] = dict(family["baby"], child_limit_multiple_birth_exception=True)
        # £4,938.45 plus £150 x 52 x 70% x 182/365, rounded up.
        working = 7660.9800
        child = 8636.6400  # 912 days at £9.47
    else:
        family["partner"] = {"age": 35, "weekly_hours": 16}
        family["baby"]["childcare_expenses"] = 100 * 26
        # £5,956.80 plus £50 x 52 x 70% x 182/365, rounded up.
        working = 6864.3100
        child = 6913.1000  # 730 days at £9.47
    sim = award(family, hours=16, income=6000)
    assert sim.calculate("working_tax_credit", 2024)[0] == pytest.approx(
        working, abs=0.001
    )
    assert sim.calculate("child_tax_credit", 2024)[0] == pytest.approx(child, abs=0.001)
