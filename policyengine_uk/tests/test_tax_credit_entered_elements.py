"""Direct assessments keep the annual calculation for that family."""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_ctc_family_element import child, situation
from policyengine_uk.tests.test_tax_credit_birth_reductions import children
from policyengine_uk.tests.test_tax_credit_births import award

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def first_child(hours, pay, couple):
    family = child(20241006, 0)
    earnings = pay / 2 if couple else pay
    if couple:
        family["partner"] = {
            "age": 35,
            "weekly_hours": 16,
            "employment_income": earnings,
        }
    return situation(
        family,
        parent={
            "weekly_hours": hours,
            "employment_income": earnings,
            "working_tax_credit_reported": 1,
        },
        benunit_inputs={"WTC_childcare_element": 1815.02},
    )


@pytest.mark.parametrize(
    "hours,pay,couple,expected",
    [
        (16, 25000, True, 4239.9200),
        (16, 28000, True, 3009.9300),
        (16, 30500, True, 1984.9300),
        (16, 20000, False, 5271.5700),
        (16, 25000, False, 3221.5800),
        (16, 28000, False, 1991.5800),
        (35, 30000, False, 2189.9300),
    ],
)
def test_entered_first_childcare(hours, pay, couple, expected):
    # Annual convention, not the law's amount. WTC is £1,815.02 plus
    # 365 x £16.32 (£13.53 for a lone parent under 30 hours).
    # SI 2002/2008 regs 7–8: taper at 41% above £7,955, then taper
    # £3,456.55 above £7,955 + the WTC maximum / 41% rounded up.
    sim = Simulation(situation=first_child(hours, pay, couple))
    assert sim.calculate("tax_credits", 2024)[0] == pytest.approx(expected, abs=0.001)


def exception_family(name):
    family = children()
    family["first"] = {"age": 6, "date_of_birth": 20180501}
    family["third"] = {"age": 2, "date_of_birth": 20220602, name: True}
    return situation(family)


@pytest.mark.parametrize(
    "name", ["is_CTC_child_limit_exception", "child_limit_multiple_birth_exception"]
)
def test_third_child_exception(name):
    # SI 2002/2007 regs 7 and 9: three children x 365 x £9.47.
    sim = Simulation(situation=exception_family(name))
    assert sim.calculate("tax_credits", 2024)[0] == pytest.approx(10369.6500, abs=0.001)


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("case", ["care", "disabled", "couple", "exception"])
def test_unrelated_birth(case, reverse):
    # The other family always has 182 days at £9.47. The entered
    # families have 365 days, including £11.43/day for disability.
    facts, expected = {
        "care": (
            situation(
                children(),
                parent={"weekly_hours": 35, "working_tax_credit_reported": 1},
                benunit_inputs={
                    "WTC_childcare_element": 3640,
                    "tax_credits_applicable_income": 30000,
                },
            ),
            7471.4500,
        ),
        "disabled": (
            situation(
                children(), benunit_inputs={"CTC_disabled_child_element": 4171.95}
            ),
            11085.0500,
        ),
        "couple": (first_child(16, 28000, True), 3009.9300),
        "exception": (exception_family("is_CTC_child_limit_exception"), 10369.6500),
    }[case]
    facts["people"]["other"] = {
        "age": {2024: 35},
        "child_tax_credit_reported": {2024: 1},
    }
    facts["people"]["new"] = {"age": {2024: 0}, "date_of_birth": {2024: 20241006}}
    members = ["other", "new"]
    facts["benunits"]["second"] = {"members": members, "would_claim_uc": {2024: False}}
    facts["households"]["second"] = {"members": members}
    amounts = [expected, 1723.5400]
    if reverse:
        facts = {k: dict(reversed(list(v.items()))) for k, v in facts.items()}
        amounts.reverse()
    sim = Simulation(situation=facts)
    assert sim.calculate("tax_credits", 2024) == pytest.approx(amounts, abs=0.001)


def test_disabled_baby_with_entered_care():
    family = children()
    family["baby"].update(date_of_birth=20240706, is_disabled_for_benefits=True)
    # £11,085.05 less 41% above £7,955 + ceil(£8,578.45 / 41%).
    sim = award(family, hours=16, income=53500, WTC_childcare_element=3640)
    assert sim.calculate("tax_credits", 2024)[0] == pytest.approx(990.0600, abs=0.001)


def test_entered_zero_with_leaver():
    family = children()
    family["older"].update(
        age=16, date_of_birth=20080501, current_education="NOT_IN_EDUCATION"
    )
    # 148 days at £10.97 for the leaver plus 365 at £9.47.
    sim = award(family, WTC_childcare_element=0)
    assert sim.calculate("tax_credits", 2024)[0] == pytest.approx(5080.1100, abs=0.001)


def test_entered_zero_before_limit():
    # 365 days of £7.62 + £1.50 and £10.88 for the working parent.
    sim = award(child(20161006, 0), 2016, 16, WTC_childcare_element=0)
    assert sim.calculate("tax_credits", 2016)[0] == pytest.approx(7300.0000, abs=0.001)


def test_second_charge_keeps_one_child_cap():
    family = children()
    family["older"]["childcare_expenses"] = 13000
    family["other"] = {"age": 2, "date_of_birth": 20220602}
    family["baby"].update(date_of_birth=20240501, childcare_expenses=468)
    # TCTM02660 interpretation: £9 increase keeps £175 / 7 x 70% x 365.
    sim = award(family, hours=16, income=6000)
    assert sim.calculate("WTC_childcare_element", 2024)[0] == pytest.approx(
        6387.5000, abs=0.001
    )


@pytest.mark.parametrize(
    "name",
    [
        "is_CTC_child_limit_exception",
        "is_CTC_child_element_included",
        "is_CTC_child_limit_own_exception",
        "is_CTC_child_limit_exempt",
        "ctc_child_limit_position",
    ],
)
def test_entered_child_limit_result(name):
    # Each entry agrees with the calculated result for a first child.
    value = name == "is_CTC_child_element_included"
    if name == "ctc_child_limit_position":
        value = 1
    sim = award(child(20241006, 0, **{name: value}))
    assert sim.calculate("CTC_child_element", 2024)[0] == pytest.approx(
        3456.5500, abs=0.001
    )


@pytest.mark.parametrize(
    "name",
    [
        "WTC_maximum_rate",
        "WTC_basic_element",
        "WTC_couple_element",
        "WTC_lone_parent_element",
        "WTC_worker_element",
        "WTC_disabled_element",
        "WTC_severely_disabled_element",
        "WTC_childcare_element",
        "CTC_maximum_rate",
        "CTC_family_element",
        "CTC_child_element",
        "CTC_disabled_child_element",
        "CTC_severely_disabled_child_element",
    ],
)
def test_zero_assessment_counts(name):
    sim = award(child(20241006, 0), hours=16, **{name: 0})
    # Check an independent component, 365 days at £9.47 or £6.68.
    if name.startswith("WTC"):
        variable, expected = "CTC_child_element", 3456.5500
    else:
        variable, expected = "WTC_basic_element", 2438.2000
    assert sim.calculate(variable, 2024)[0] == pytest.approx(expected, abs=0.001)


@pytest.mark.parametrize(
    "dob,older,baby,expected",
    [
        (20240908, 5200, 4524, 3367.7600),
        (20240908, 5200, 4940, 3640.0000),
        (20240907, 5200, 4524, 3376.4400),
        # £187 a week lasts four weeks: from Sunday 11 August, 127 days.
        (20240814, 5200, 4524, 3610.7000),
        # £200 a week outlasts the older child's care: from Sunday 1 September.
        (20240907, 5200, 10400, 5814.0500),
        (20241006, 5200, 5200, 3360.7800),
        # Actual spending and mixed entries record the input convention,
        # not the law's amount. £2,200 / 52 rounds up to £43 a week.
        (20240908, 2200, 2600, 1565.2000),
        (20241006, 2200, 2600, 1572.1900),
        (20240908, 2200, 4524, 2486.6800),
    ],
)
def test_charge_ending_in_september(dob, older, baby, expected):
    # Reg 7: round up each period's 70% x weekly cost x 52 x days / 365.
    # 155 days to 7 September, then 210 days (182 from 6 October).
    # On 7 September itself the two charges overlap for a day.
    family = children()
    family["older"].update(age=15, date_of_birth=20090501, childcare_expenses=older)
    family["other"] = {"age": 2, "date_of_birth": 20220602}
    family["baby"].update(date_of_birth=dob, childcare_expenses=baby)
    sim = award(family, hours=16, income=6000)
    assert sim.calculate("WTC_childcare_element", 2024)[0] == pytest.approx(
        expected, abs=0.001
    )


@pytest.mark.parametrize(
    "older,baby,joint,expected",
    [
        (5200, 10400, False, 7270.0400),
        (0, 9100.52, False, 3185.0000),
        (0, 9100, True, 3176.2800),
        (5200, 936, False, 3966.7100),
        # The next three use 26 weeks of spending, not the law's amount.
        (5200, 5200, False, 5455.0200),
        (0, 4550.26, False, 1597.2200),
        (0, 4550, True, 1597.2200),
    ],
)
def test_charge_from_october(older, baby, joint, expected):
    # 183 days on the old charge and 182 on the new one. £175.01
    # rounds to £176, so the £25 daily limit applies for one child.
    family = children()
    family["other"] = {"age": 2, "date_of_birth": 20220602}
    if joint:
        family["partner"] = {"age": 35, "weekly_hours": 16}
    family["older"]["childcare_expenses"] = older
    family["baby"]["childcare_expenses"] = baby
    sim = award(family, hours=16, income=6000)
    assert sim.calculate("WTC_childcare_element", 2024)[0] == pytest.approx(
        expected, abs=0.001
    )


@pytest.mark.parametrize("pay,expected", [(30000, 6983.0000), (45000, 833.0000)])
def test_entered_disability_maximum(pay, expected):
    # 365 x (2 x £9.47 + £11.43) less 41% above £19,995.
    sim = award(children(), income=pay, CTC_disabled_child_element=4171.95)
    assert sim.calculate("CTC_maximum_rate", 2024)[0] == pytest.approx(
        11085.0500, abs=0.001
    )
    assert sim.calculate("tax_credits", 2024)[0] == pytest.approx(expected, abs=0.001)


@pytest.mark.parametrize(
    "pay,care,disability",
    [
        (30000, 5738.4400, 5250.0100),
        (40000, 1681.1200, 1437.5600),
        (45000, 658.9300, 415.3700),
    ],
)
def test_underlying_facts_keep_periods(pay, care, disability):
    # Reg 8: 183 days with one child, 182 with two. The older child
    # has £100/week of care or £11.43/day of disability throughout.
    family = children()
    family["older"]["childcare_expenses"] = 5200
    working = award(family, hours=35, income=pay)
    assert working.calculate("tax_credits", 2024)[0] == pytest.approx(care, abs=0.001)
    family["older"] = {
        "age": 4,
        "date_of_birth": 20200501,
        "is_disabled_for_benefits": True,
    }
    other = award(family, income=pay)
    assert other.calculate("tax_credits", 2024)[0] == pytest.approx(
        disability, abs=0.001
    )


def test_first_childcare_agrees_with_entry():
    # The same £1,815.02 element as the joint case, this time calculated.
    # 182 x £16.32 + £1,815.02 - £4,097.96 + 182 x £9.47.
    family = child(20241006, 0, childcare_expenses=5200)
    family["partner"] = {"age": 35, "weekly_hours": 16}
    sim = award(family, hours=16, income=28000)
    assert sim.calculate("tax_credits", 2024)[0] == pytest.approx(2410.8400, abs=0.001)
