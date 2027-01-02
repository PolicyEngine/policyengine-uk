"""UC regulations 21, 22 and 24: floor each assessment period separately."""

import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.utils.scenario import Scenario

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def family(pension, category, amount, year=2026, age=9, scotland=False):
    component = "cdp_care" if scotland else "dla_sc"
    members = ["parent", "child"]
    return {
        "people": {
            "parent": {
                "age": {year: 58},
                "private_pension_income": {year: pension},
            },
            "child": {
                "age": {year: age},
                component: {year: amount},
                component + "_category": {year: category},
                "is_blind": {year: False},
                "dla_m": {year: 0},
            },
        },
        "benunits": {"family": {"members": members}},
        "households": {
            "home": {
                "members": members,
                "region": {year: "SCOTLAND" if scotland else "LONDON"},
            }
        },
    }


def test_two_higher_months():
    sim = Simulation(situation=family(9883.68, "HIGHER", 993.20))
    # Two months at 728.84 + 514.71 - 823.64.
    assert sim.calculate("universal_credit", 2026)[0] == pytest.approx(
        839.8200, abs=0.001
    )


@pytest.mark.parametrize("scotland", [False, True])
@pytest.mark.parametrize(
    "savings, category, amount, expected",
    [
        # Reg 18(1)(a): capital above £16,000.
        (17000, "HIGHER", 2979.60, 0.0000),
        (16000.01, "HIGHER", 2979.60, 0.0000),
        (50000, "MIDDLE", 1994.20, 0.0000),
        # At £16,000 reg 72 counts £4.35 for each of 40 steps, £174 a month:
        # 12 * (728.84 - 174) + 6 * 514.71.
        (16000, "HIGHER", 2979.60, 9746.3400),
    ],
)
def test_no_addition_above_the_capital_limit(
    savings, category, amount, expected, scotland
):
    situation = family(0, category, amount, scotland=scotland)
    situation["households"]["home"]["savings"] = {2026: savings}
    sim = Simulation(situation=situation)
    for name in (
        "universal_credit_pre_benefit_cap",
        "universal_credit",
    ):
        assert sim.calculate(name, 2026)[0] == pytest.approx(expected, abs=0.001)
    if expected == 0:
        assert sim.calculate("scottish_child_payment", 2026).sum() == 0


@pytest.mark.parametrize("savings", [17000, 16000.01])
def test_no_increase_above_the_capital_limit(savings):
    # The temporary increase ended within 2021-22 and needs entitlement too.
    situation = family(0, "HIGHER", 2329.60, year=2021)
    situation["households"]["home"]["savings"] = {2021: savings}
    sim = Simulation(situation=situation)
    assert sim.calculate("universal_credit", 2021)[0] == 0


def test_leaver_with_an_addition_of_their_own():
    """A student whose only child leaves school in September 2021. That child's
    own addition stays spread over the months to August, which is too little,
    and this change moves nothing."""
    facts = family(0, "HIGHER", 2329.60, year=2021, age=16)
    facts["people"]["parent"] = {
        "age": {2021: 40},
        "current_education": {2021: "TERTIARY"},
        "is_in_full_time_education": {2021: True},
    }
    facts["people"]["child"].update(
        months_since_last_birthday={2021: 7},
        current_education={2021: "NOT_IN_EDUCATION"},
    )
    sim = Simulation(situation=facts)
    assert sim.calculate("universal_credit", 2021)[0] == pytest.approx(
        4519.4400, abs=0.01
    )


def test_no_addition_from_pension_age():
    # Welfare Reform Act 2012 s 4(1)(b).
    situation = family(0, "HIGHER", 2979.60)
    situation["people"]["parent"]["age"] = {2026: 70}
    sim = Simulation(situation=situation)
    assert sim.calculate("universal_credit", 2026)[0] == 0


def half_of_other_income():
    from policyengine_uk.model_api import YEAR, BenUnit, Variable

    class uc_income_reduction(Variable):
        value_type = float
        entity = BenUnit
        label = "half of other income"
        definition_period = YEAR

        def formula(benunit, period, parameters):
            return benunit("uc_unearned_income", period) / 2

    class replaced(Reform):
        def apply(self):
            self.update_variable(uc_income_reduction)

    return replaced


def no_reduction():
    class neutralized(Reform):
        def apply(self):
            self.neutralize_variable("uc_income_reduction")

    return neutralized


@pytest.mark.parametrize(
    "reform, pension, expected",
    [
        # 12 * 728.84 + 2 * 514.71, less nothing or half the pension.
        (no_reduction, 9883.68, 9775.5000),
        (no_reduction, 0.24, 9775.5000),
        (half_of_other_income, 9883.68, 4833.6600),
        (half_of_other_income, 0.48, 9775.2600),
    ],
)
def test_reform_of_the_income_reduction(reform, pension, expected):
    sim = Simulation(situation=family(pension, "HIGHER", 993.20), reform=reform())
    assert sim.calculate("universal_credit", 2026)[0] == pytest.approx(
        expected, abs=0.001
    )


@pytest.mark.parametrize(
    "pension, amount, rate, expected",
    [
        # SI 2013/380 Sch 6 paras 1(2), 3(1)(a) and 4. 15% of 424.90 is
        # 63.735, rounded to 63.74.
        # Two months with an award: 2 * (419.91 - 63.74).
        (9883.68, 993.20, 0.15, 712.3400),
        # One month with an award of 10.00, and 5% is 21.25. A penny stays.
        (14802.60, 496.60, 0.05, 0.0100),
        # Ten months of 10.00 keep a penny each, two of 524.71 pay 63.74.
        (8626.08, 993.20, 0.15, 922.0400),
        # Ordinary months of 63.74, 63.75 and 63.76: 1, 1 and 2 pennies stay.
        (7981.20, 993.20, 0.15, 1029.5200),
        (7981.08, 993.20, 0.15, 1029.5400),
        (7980.96, 993.20, 0.15, 1029.6600),
    ],
)
def test_debts_come_out_of_each_month(pension, amount, rate, expected):
    situation = family(pension, "HIGHER", amount)
    situation["benunits"]["family"].update(
        uc_has_deduction={2026: True}, uc_deduction_rate={2026: rate}
    )
    sim = Simulation(situation=situation)
    assert sim.calculate("universal_credit", 2026)[0] == pytest.approx(
        expected, abs=0.001
    )


@pytest.mark.parametrize(
    "income, amount, debts, expected",
    [
        # Regs 6, 22 and 54: 55% of 1980.10 less 710 is 698.555, so 698.56.
        # Two months of 1243.55 - 698.56 and ten of 728.84 - 698.56.
        ("uc_individual_earned_income", 23761.20, False, 1392.7800),
        # 2 * (544.99 - 63.74), and a penny stays in each month of 30.28.
        ("uc_individual_earned_income", 23761.20, True, 962.6000),
        # Months of 559.16 and 44.45 after income tax and National Insurance.
        ("employment_income", 27684, True, 990.9400),
    ],
)
def test_earnings_deduction_in_whole_pennies(income, amount, debts, expected):
    situation = family(0, "HIGHER", 993.20, age=8)
    situation["people"]["parent"][income] = {2026: amount}
    if debts:
        situation["benunits"]["family"].update(
            uc_has_deduction={2026: True}, uc_deduction_rate={2026: 0.15}
        )
    sim = Simulation(situation=situation)
    assert sim.calculate("universal_credit", 2026)[0] == pytest.approx(
        expected, abs=0.001
    )


@pytest.mark.parametrize(
    "pension,amount,age,expected",
    [
        (13546.08, 5466.50, 8, 1032.3900),  # 9 * (514.71 - 400)
        (10546.08, 2326.57, 9, 103.5300),  # 7 * (164.79 - 150)
        (0, 2326.57, 9, 9899.6100),  # 12 * 728.84 + 7 * 164.79
    ],
)
def test_middle_care(pension, amount, age, expected):
    sim = Simulation(situation=family(pension, "MIDDLE", amount, age=age))
    assert sim.calculate("universal_credit", 2026)[0] == pytest.approx(
        expected, abs=0.001
    )


@pytest.mark.parametrize("amount,months", [(4466.79, 10), (4466.80, 11), (4466.81, 11)])
def test_half_month(amount, months):
    # 52 * (60 + 10.5 / 12 * (89.60 - 60)) = 4466.80.
    sim = Simulation(situation=family(0, "MIDDLE", amount, year=2021))
    high = sim.calculate("uc_individual_severely_disabled_child_element", 2021)
    assert high[1] == pytest.approx(months * 402.4100, abs=0.001)


def test_zero_middle_rate():
    reform = Reform.from_dict(
        {"gov.dwp.dla.self_care.middle": {"2026-01-01.2026-12-31": 0}},
        country_id="uk",
    )
    sim = Simulation(situation=family(0, "MIDDLE", 0.01), reform=reform)
    lower = sim.calculate("uc_individual_disabled_child_element", 2026)
    assert lower[1] == pytest.approx(1977.4800, abs=0.001)  # 12 * 164.79


@pytest.mark.parametrize(
    "year, age, pension, amount, months, expected",
    [
        # SSI 2020/351 regs 19(2)(d) and 20(1): a week that the award covers in
        # part counts. 30 days from 6 April are five weeks and 61 are nine.
        (2026, 9, 9883.68, 496.60, 1, 141.0000),  # 5 * 28.20
        (2026, 9, 9883.68, 993.20, 2, 253.8000),  # 9 * 28.20
        (2026, 9, 9883.68, 2979.60, 6, 761.4000),  # 27 * 28.20
        (2026, 9, 9883.68, 5959.20, 12, 1466.4000),  # 52 * 28.20
        # Without the addition the award lasts all year.
        (2026, 9, 0, 496.60, 12, 1466.4000),
        # £20 for children under six, and from 14 November 2022 £25 for
        # children under 16: 32 weeks, then 20.
        (2022, 4, 8400, 1201.20, 3, 260.0000),  # 13 * 20
        (2022, 9, 8400, 1201.20, 3, 0.0000),
        (2022, 4, 8400, 4004.00, 10, 940.0000),  # 32 * 20 + 12 * 25
        (2022, 9, 8400, 4004.00, 10, 300.0000),  # 12 * 25
        (2022, 9, 8400, 4804.80, 12, 500.0000),  # 20 * 25
    ],
)
def test_scottish_child_payment_for_the_weeks_of_the_award(
    year, age, pension, amount, months, expected
):
    sim = Simulation(
        situation=family(pension, "HIGHER", amount, year=year, age=age, scotland=True)
    )
    assert sim.calculate("num_uc_award_months", year)[0] == months
    assert sim.calculate("scottish_child_payment", year)[1] == pytest.approx(
        expected, abs=0.001
    )


@pytest.mark.parametrize(
    "amount, expected",
    [(993.20, 360.0000), (5959.20, 2080.0000)],  # 9 * 40, 52 * 40
)
def test_baby_bonus_for_the_weeks_of_the_award(amount, expected):
    bonus = "gov.contrib.scotland.scottish_child_payment."
    scenario = Scenario(
        applied_before_data_load=True,
        parameter_changes={bonus + "in_effect": True, bonus + "under_one": 40},
    )
    sim = Simulation(
        situation=family(9883.68, "HIGHER", amount, age=0, scotland=True),
        scenario=scenario,
    )
    assert sim.calculate("scottish_child_payment", 2026)[1] == pytest.approx(
        expected, abs=0.001
    )


@pytest.mark.parametrize("scotland", [False, True])
def test_childcare_choice_counts_the_weeks_of_the_award(scotland):
    """One month of Universal Credit brings £141 of Scottish Child Payment, not
    £1,466.40, so a top-up of £1,000 (20% of £5,000) is worth more."""
    facts = family(14400, "HIGHER", 496.60, age=8, scotland=scotland)
    facts["people"]["parent"]["employment_income"] = {2026: 12000}
    facts["people"]["parent"]["employment_income_tax_paid"] = {2026: 0}
    facts["people"]["child"]["childcare_expenses"] = {2026: 5000}
    facts["people"]["child"]["tax_free_childcare_uses_qualifying_provider"] = {
        2026: True
    }
    sim = Simulation(situation=facts)
    assert sim.calculate("tax_free_childcare", 2026).sum() == pytest.approx(
        1000.0000, abs=0.001
    )
    assert sim.calculate("universal_credit", 2026)[0] == 0
    assert sim.calculate("scottish_child_payment", 2026).sum() == 0


def test_supplied_award_counts_for_the_year():
    facts = family(9883.68, "HIGHER", 993.20, scotland=True)
    for name in ("universal_credit", "universal_credit_pre_benefit_cap"):
        facts["benunits"]["family"].pop("universal_credit", None)
        facts["benunits"]["family"][name] = {2026: 839.82}
        sim = Simulation(situation=facts)
        assert sim.calculate("num_uc_award_months", 2026)[0] == 12


@pytest.mark.parametrize("reverse", [False, True])
def test_siblings_and_another_family(reverse):
    facts = family(14793.36, "HIGHER", 993.20)
    facts["people"]["sibling"] = {
        "age": {2026: 6},
        "dla_sc_category": {2026: "MIDDLE"},
        "dla_sc": {2026: 1329.47},
    }
    facts["people"]["other"] = {"age": {2026: 40}}
    facts["benunits"]["family"]["members"] = ["parent", "child", "sibling"]
    facts["benunits"]["other"] = {"members": ["other"]}
    if reverse:
        for key in ("people", "benunits"):
            facts[key] = dict(reversed(facts[key].items()))
    facts["households"]["home"]["members"] = list(facts["people"])
    sim = Simulation(situation=facts)
    # £200 above 424.90 + 2 * 303.94. Only the two months of overlap pay.
    expected = [959.0000, 5098.8000]  # 2 * (514.71 + 164.79 - 200), 12 * 424.90
    assert sim.calculate("universal_credit", 2026).tolist() == pytest.approx(
        expected[::-1] if reverse else expected, abs=0.001
    )


@pytest.mark.parametrize("penny", [-0.01, 0, 0.01])
@pytest.mark.parametrize("limit", [728.84, 1243.55])
def test_monthly_floor(limit, penny):
    income = limit + penny
    sim = Simulation(situation=family(12 * income, "HIGHER", 993.20))
    expected = 2 * max(0, 1243.5500 - income) + 10 * max(0, 728.8400 - income)
    assert sim.calculate("universal_credit", 2026)[0] == pytest.approx(
        expected, abs=0.001
    )


def test_childcare_limit_changes_after_two_higher_months():
    facts = family(20160, "HIGHER", 993.20, year=2023)
    facts["people"]["parent"]["employment_income"] = {2023: 6000}
    facts["people"]["child"]["childcare_expenses"] = {2023: 16000}
    sim = Simulation(situation=facts)
    # 2 * (368.74 + 315 + 646.35 + 456.89 - 1680). The later
    # maximum of 368.74 + 315 + 950.92 is below the pension.
    assert sim.calculate("universal_credit", 2023)[0] == pytest.approx(
        213.9600, abs=0.001
    )


@pytest.mark.parametrize(
    "year,pay,pension,childcare,amount,expected",
    [
        # Below the floor all year. 2023-24: 5 * 953.32 + 7 * 683.74 of
        # ordinary maximum, 5 * 1062.50 + 7 * 950.92 of childcare and
        # 2 * 456.89. 2026-27: 5 * 1080.72 + 7 * 728.84 + 2 * 514.71.
        (2023, 6000, 0, 15000, 881.83, 22435.5000),
        (2026, 6000, 0, 0, 993.20, 11534.9000),
        # 2 * (1080.72 + 514.71 - 750) + 3 * (1080.72 - 750). From September
        # the maximum is 728.84.
        (2026, 0, 9000, 0, 993.20, 2683.0200),
        (2026, 0, 10800, 0, 993.20, 1933.0200),  # The same with 900.
        (2026, 0, 14400, 0, 993.20, 790.8600),  # 2 * (1595.43 - 1200)
    ],
)
@pytest.mark.parametrize("reverse", [False, True])
def test_sibling_who_leaves_school(
    year, pay, pension, childcare, amount, expected, reverse
):
    facts = family(pension, "HIGHER", amount, year=year)
    facts["people"]["parent"]["employment_income"] = {year: pay}
    facts["people"]["child"]["childcare_expenses"] = {year: childcare}
    facts["people"]["leaver"] = {
        "age": {year: 16},
        "months_since_last_birthday": {year: 7},
        "current_education": {year: "NOT_IN_EDUCATION"},
    }
    if reverse:
        facts["people"] = dict(reversed(facts["people"].items()))
    members = list(facts["people"])
    facts["benunits"]["family"]["members"] = members
    facts["households"]["home"]["members"] = members
    sim = Simulation(situation=facts)
    # Both additions of £514.71 (£456.89) fall before September.
    assert sim.calculate("universal_credit", year)[0] == pytest.approx(
        expected, abs=0.001
    )


RELEVANT = "council_tax_reduction_relevant_universal_credit_payments"


@pytest.mark.parametrize(
    "pay,pension,amount,expected",
    [
        # SSI 2021/249 reg 57(2)(d)(i): the lower of the month's child element,
        # 303.94 or 818.65 with the addition, and its award.
        (19200, 0, 2979.60, 6735.5400),  # 6 * 818.65 + 6 * 303.94
        (19200, 0, 993.20, 4676.7000),  # 2 * 818.65 + 10 * 303.94
        (0, 5400, 2979.60, 6434.3400),  # 424.90 - 450 = -25.10 each month
        (19200, 0, 5959.20, 9823.8000),  # 12 * 818.65
        (19200, 0, 0, 3647.2800),  # 12 * 303.94
    ],
)
def test_scottish_council_tax_reduction(pay, pension, amount, expected):
    facts = family(
        pension, "HIGHER" if amount else "NONE", amount, age=8, scotland=True
    )
    facts["people"]["parent"].update(age={2026: 40}, employment_income={2026: pay})
    sim = Simulation(situation=facts)
    assert sim.calculate(RELEVANT, 2026)[0] == pytest.approx(expected, abs=0.001)


@pytest.mark.parametrize(
    "childcare, expected",
    [
        # 85% of a month's 804.30 is 683.655, which rounds up (UC reg 6).
        (9651.59, 12880.5000),  # 12 * (303.94 + 683.65) + 2 * 514.71
        (9651.60, 12880.6200),  # 12 * (303.94 + 683.66) + 2 * 514.71
    ],
)
def test_scottish_council_tax_reduction_rounds_childcare(childcare, expected):
    facts = family(0, "HIGHER", 993.20, age=8, scotland=True)
    facts["people"]["parent"]["employment_income"] = {2026: 6000}
    facts["people"]["child"]["childcare_expenses"] = {2026: childcare}
    sim = Simulation(situation=facts)
    assert sim.calculate(RELEVANT, 2026)[0] == pytest.approx(expected, abs=0.002)


@pytest.mark.parametrize(
    "pension,expected",
    [
        # The elements are 1170.53 for two months, 655.82 for three and 303.94
        # from September. The award is 24.90 more or 25.10 less.
        (4800, 6436.1000),
        (5400, 6134.9000),
    ],
)
def test_scottish_council_tax_reduction_after_school(pension, expected):
    facts = family(pension, "HIGHER", 993.20, age=8, scotland=True)
    facts["people"]["leaver"] = {
        "age": {2026: 16},
        "months_since_last_birthday": {2026: 7},
        "current_education": {2026: "NOT_IN_EDUCATION"},
    }
    members = list(facts["people"])
    facts["benunits"]["family"]["members"] = members
    facts["households"]["home"]["members"] = members
    sim = Simulation(situation=facts)
    assert sim.calculate(RELEVANT, 2026)[0] == pytest.approx(expected, abs=0.001)


@pytest.mark.parametrize(
    "childcare,expected",
    [
        # 85% of 804.30 a month is 683.655, which rounds up (reg. 6).
        (9651.59, 17979.3000),  # 12 * (728.84 + 683.65) + 2 * 514.71
        (9651.60, 17979.4200),  # 12 * (728.84 + 683.66) + 2 * 514.71
        (9651.61, 17979.4200),
    ],
)
def test_half_penny_of_childcare(childcare, expected):
    facts = family(0, "HIGHER", 993.20, age=8)
    facts["people"]["parent"]["employment_income"] = {2026: 6000}
    facts["people"]["child"]["childcare_expenses"] = {2026: childcare}
    sim = Simulation(situation=facts)
    assert sim.calculate("universal_credit", 2026)[0] == pytest.approx(
        expected, abs=0.001
    )
    # Pay is below the work allowance. Rounding down twelve times takes at most 6p.
    assert 0 <= sim.calculate("uc_income_reduction", 2026)[0] <= 0.06


def test_childcare_choice_uses_the_award_that_is_paid():
    facts = family(14649.72, "HIGHER", 1489.80, age=8)
    facts["people"]["parent"]["employment_income"] = {2026: 12000}
    facts["people"]["parent"]["employment_income_tax_paid"] = {2026: 0}
    facts["people"]["child"]["childcare_expenses"] = {2026: 9651.60}
    facts["people"]["child"]["tax_free_childcare_uses_qualifying_provider"] = {
        2026: True
    }
    sim = Simulation(situation=facts)
    # 12 * (728.84 + 683.66 - 1220.81 - 159.50) + 3 * 514.71, more than the
    # top-up of 20% of 9,651.60, 1,930.32.
    assert sim.calculate("universal_credit", 2026)[0] == pytest.approx(
        1930.4100, abs=0.001
    )
    assert sim.calculate("tax_free_childcare", 2026).sum() == 0


@pytest.mark.parametrize("reverse", [False, True])
def test_debts_beside_a_school_leaver_in_2021(reverse):
    facts = family(0, "HIGHER", 776.53, year=2021, age=8)
    facts["people"]["leaver"] = {
        "age": {2021: 16},
        "months_since_last_birthday": {2021: 7},
        "current_education": {2021: "NOT_IN_EDUCATION"},
    }
    if reverse:
        facts["people"] = dict(reversed(facts["people"].items()))
    members = list(facts["people"])
    facts["benunits"]["family"] = {
        "members": members,
        "uc_has_deduction": {2021: True},
        "uc_deduction_rate": {2021: 0.15},
    }
    facts["households"]["home"]["members"] = members
    sim = Simulation(situation=facts)
    # 2 * 1333.50 + 3 * 931.09 + 694.01 + 6 * 607.34 before debts. 15% of 411.51
    # is 61.73 for six months, and of 324.84 is 48.73 for six.
    assert sim.calculate("universal_credit_pre_benefit_cap", 2021)[0] == pytest.approx(
        9798.3200, abs=0.001
    )
    assert sim.calculate("uc_deductions", 2021)[0] == pytest.approx(662.7600, abs=0.001)
    assert sim.calculate("universal_credit", 2021)[0] == pytest.approx(
        9135.5600, abs=0.001
    )


def test_student_income_in_higher_months():
    facts = family(9883.68, "HIGHER", 993.20, scotland=True)
    facts["people"]["parent"]["student_loan_counted_for_benefits"] = {2026: 3000}
    facts["people"]["parent"]["uc_student_income_assessment_periods"] = {2026: 9}
    sim = Simulation(situation=facts)
    # 2 * (419.91 - (333.33 - 110)). No award in the other ten months.
    assert sim.calculate("universal_credit", 2026)[0] == pytest.approx(
        393.1600, abs=0.001
    )


@pytest.mark.parametrize(
    "earnings,expected",
    [(33008.28, 0.0200), (33008.40, 0.0000), (33008.52, 0.0000)],
)
def test_scottish_taper_limit(earnings, expected):
    facts = family(1453.92, "HIGHER", 993.20, age=8, scotland=True)
    facts["people"]["parent"]["uc_individual_earned_income"] = {2026: earnings}
    sim = Simulation(situation=facts)
    # 1243.55 - 121.16 - round_half_up(2040.70 * 55%) = 0.
    assert sim.calculate("universal_credit", 2026)[0] == pytest.approx(
        expected, abs=0.001
    )
    if not expected:
        for name in ("scottish_child_payment", "winter_heating_payment"):
            assert sim.calculate(name, 2026).sum() == 0.0000


def test_london_taper_limit():
    facts = family(8168.76, "HIGHER", 993.20, age=8)
    facts["people"]["parent"]["employment_income"] = {2026: 24000}
    sim = Simulation(situation=facts)
    # 1243.55 - 680.73 - round_half_up(1023.30 * 55%) = 0.
    assert sim.calculate("universal_credit", 2026)[0] == 0.0000
    assert sim.calculate("cold_weather_payment", 2026).sum() == 0.0000


@pytest.mark.parametrize("extra", range(21))
def test_monthly_childcare_debts(extra):
    facts = family(0, "HIGHER", 993.20, age=8)
    facts["people"]["parent"]["employment_income"] = {2026: 6000}
    facts["people"]["child"]["childcare_expenses"] = {2026: 12 * (500 + extra / 100)}
    facts["benunits"]["family"].update(
        uc_has_deduction={2026: True}, uc_deduction_rate={2026: 0.15}
    )
    sim = Simulation(situation=facts)
    # Reg 34 covers 85%. Sch 6 takes 15% of 424.90, or 63.74 each month.
    childcare = ((50000 + extra) * 85 + 50) // 100
    award = (12 * (72884 + childcare) + 2 * 51471) / 100
    assert sim.calculate("uc_deductions", 2026)[0] == pytest.approx(764.8800, abs=0.001)
    assert sim.calculate("universal_credit_pre_benefit_cap", 2026)[0] == pytest.approx(
        award, abs=0.001
    )
    assert sim.calculate("universal_credit", 2026)[0] == pytest.approx(
        award - 764.8800, abs=0.001
    )
    assert sim.calculate("uc_income_reduction", 2026)[0] >= 0
