"""Tax credit periods with supplied amounts and changes to existing charges."""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_ctc_family_element import situation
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


def family_of(year, *children):
    """Children as (date of birth, weekly charge). None leaves the charge out."""
    facts = {}
    for i, (born, weekly) in enumerate(children):
        age = year - born // 10000 - (born % 10000 > 1006)
        facts[f"child_{i}"] = {"age": age, "date_of_birth": born}
        if weekly is not None:
            facts[f"child_{i}"]["childcare_expenses"] = round(weekly * 52, 2)
    return facts


PAID = (20200501, 50), (20220602, 50)


@pytest.mark.parametrize(
    "year,born,expected",
    [
        # £100 a week to £300: £9.972603 a day, then £29.917808, each period
        # rounded up. The higher charge starts on the Sunday.
        (2024, 20240405, 10920.0000),  # before the year: 365 days
        (2024, 20240406, 10920.0000),  # Saturday 6 April: 365
        (2024, 20240407, 10900.0700),  # Sunday: 9.98 + 364 days, 10890.09
        (2024, 20240413, 10900.0700),  # Saturday of the same week
        (2024, 20240414, 10760.4500),  # Sunday: 79.79 + 357 days, 10680.66
        (2024, 20241009, 7270.0400),  # 183 days, 1824.99 + 182, 5445.05
        (2024, 20250331, 3779.6300),  # 358 days, 3570.20 + 7, 209.43
        (2024, 20250405, 3779.6300),  # the year's last day, same week
        (2024, 20250406, 3640.0000),  # next year
        # 366 days: £9.945355, then £29.836066.
        (2023, 20230408, 10920.0000),  # Saturday: from Thursday 6 April
        (2023, 20230409, 10860.3400),  # Sunday: 29.84 + 363 days, 10830.50
        (2023, 20240229, 4455.5300),  # 325 days, 3232.25 + 41, 1223.28
        (2023, 20240405, 3759.3500),  # 360 days, 3580.33 + 6, 179.02
        (2023, 20240406, 3640.0000),  # next year, though in the same week
        (2023, 20240601, 3640.0000),
    ],
)
def test_rise_counts_from_its_sunday(year, born, expected):
    sim = award(family_of(year, *PAID, (born, 200)), year, hours=16, income=6000)
    assert sim.calculate("WTC_childcare_element", year)[0] == pytest.approx(
        expected, abs=0.001
    )


@pytest.mark.parametrize(
    "before,weekly,expected",
    [
        # Born on Wednesday 9 October 2024: 183 days, then 182 from 6 October.
        ((50, 50), None, 3640.0000),
        ((50, 50), 0, 3640.0000),
        ((50, 50), 8.99, 3640.0000),
        ((50, 50), 9, 3640.0000),  # £109 a week is no change
        ((50, 50), 9.01, 3821.5100),  # £110: 1824.99 + 1996.52
        ((50, 50), 10, 3821.5100),
        ((50, 50), 11, 3839.6600),  # £111: 1824.99 + 2014.67
        # £175 a week for one child becomes £300 for two, on the same Sunday.
        ((175,), 9, 6370.0000),
        ((175,), 10, 6551.5100),  # 3193.73 + 182 days of £185, 3357.78
        # Above £175: 183 x £25 x 70% = 3202.50.
        ((200,), 20, 7195.5400),  # £220: + 3993.04
        ((200,), 99, 8629.4000),  # £299: + 5426.90
        ((200,), 100, 8647.5500),  # £300: + 5445.05
        ((200,), 101, 8662.8700),  # 182 x £42.86 x 70%, 5460.37
    ],
)
def test_size_of_the_rise(before, weekly, expected):
    older = [(born, paid) for (born, _), paid in zip(PAID, before)]
    sim = award(family_of(2024, *older, (20241009, weekly)), hours=16, income=6000)
    assert sim.calculate("WTC_childcare_element", 2024)[0] == pytest.approx(
        expected, abs=0.001
    )


@pytest.mark.parametrize(
    "children,expected",
    [
        # A first charge starts on Saturday 12 October: 176 days of £100.
        ([(20200501, None), (20241012, 100)], 1755.1800),
        # First charges on Friday and Saturday: £100 from Friday, 177 days.
        ([(20200501, None), (20241011, 50), (20241012, 50)], 1765.1600),
        # £6 on Friday and £6 on Saturday make £112 from Sunday 6 October.
        ([*PAID, (20241011, 6), (20241012, 6)], 3857.8100),
        # £6 in April is no change. With £6 on Wednesday 5 March it is £112
        # from Sunday 2 March: 330 days, 3290.96 + 35, 390.93.
        ([*PAID, (20240413, 6), (20250305, 6)], 3681.8900),
        # 9.98, then £150 for 329 days, 4921.48, and £210 for 35, 732.99.
        ([*PAID, (20240413, 50), (20250305, 60)], 5664.4500),
    ],
)
def test_first_charges_and_two_births(children, expected):
    sim = award(family_of(2024, *children), hours=16, income=6000)
    assert sim.calculate("WTC_childcare_element", 2024)[0] == pytest.approx(
        expected, abs=0.001
    )


@pytest.mark.parametrize(
    "income,working,child",
    [
        # Born on Saturday 12 October, with £100 a week before and £300 after.
        # WTC periods of 183 and 182 days: £4,300.98 and £7,907.51.
        # CTC periods of 183, 6 and 176: £1,733.01, £56.82 and £3,333.44.
        (6000, 12208.4900, 5123.2700),
        # 41% of £7,520.54 - £3,988.40 and £7,479.45 - £3,966.61.
        (15000, 9320.0600, 5123.2700),
        # £4,300.98 and £4,506.83 off WTC. £230.62 off CTC before 6 October.
        (30000, 3400.6800, 4892.6500),
        # £4,300.98 and £7,573.41 off WTC, £1,733.01 off CTC.
        (45000, 334.1000, 3390.2600),
        # WTC is used up. £2,642.39 is left off the last CTC period.
        (60000, 0.0000, 691.0500),
    ],
)
def test_income_reduction_uses_the_same_sunday(income, working, child):
    children = family_of(2024, (20200501, 100), (20241012, 200))
    sim = award(children, hours=16, income=income)
    assert sim.calculate("working_tax_credit", 2024)[0] == pytest.approx(
        working, abs=0.001
    )
    assert sim.calculate("child_tax_credit", 2024)[0] == pytest.approx(child, abs=0.001)


@pytest.mark.parametrize("reverse", [False, True])
def test_rises_in_two_families(reverse):
    """Each family keeps its own Sunday: 7 April, 6 October or none."""
    people, families = {}, {}
    for born, weekly in ((20240413, 200), (20241009, 200), (20241009, 9)):
        name = f"family_{born}_{weekly}"
        facts = situation(
            family_of(2024, *PAID, (born, weekly)),
            2024,
            {"weekly_hours": 16, "working_tax_credit_reported": 1},
            {"tax_credits_applicable_income": 6000},
        )
        own = {f"{name}_{key}": person for key, person in facts["people"].items()}
        people.update(own)
        families[name] = {**facts["benunits"]["family"], "members": list(own)}
    expected = [10900.0700, 7270.0400, 3640.0000]
    if reverse:
        people = dict(reversed(list(people.items())))
        families = dict(reversed(list(families.items())))
        expected.reverse()
    home = {"home": {"members": list(people)}}
    sim = Simulation(
        situation={"people": people, "benunits": families, "households": home}
    )
    assert sim.calculate("WTC_childcare_element", 2024).tolist() == pytest.approx(
        expected, abs=0.001
    )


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
