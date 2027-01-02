import numpy as np
import pytest

from policyengine_uk import Simulation

P = ["payroll_giving", "employment_deductions", "taxable_employment_income",
     "adjusted_total_income", "adjusted_net_income", "personal_allowance", "income_tax"]
B = ["child_benefit", "universal_credit", "tax_credits_current_year_income",
     "tax_credits", "housing_benefit", "pension_credit"]


def home(homes, region="LONDON", years=(2024, 2025), **house):
    people, units, houses = {}, {}, {}
    for i, members in enumerate(homes):
        names = []
        for j, facts in enumerate(members):
            name = f"h{i}p{j}"
            names.append(name)
            people[name] = facts
        unit = {"members": names}
        units[f"b{i}"] = {**unit, **house.get("unit", {})}
        houses[f"h{i}"] = {**unit, "region": {min(years): region}, **house.get("house", {})}
    return {"people": people, "benunits": units, "households": houses}


def giver(pay, gift=35_000, first=2024, age=35, **facts):
    return {"age": {first: age}, "employment_income": {first: 60_000, first + 1: pay},
            "payroll_giving": {first: gift}, **facts}


CASES = {
    "headline": (home([[giver(0)]]), 2025, P, {}),
    "headline_omitted_pay": (home([[{"age": {2024: 35}, "payroll_giving": {2024: 1000}}]]), 2025, P, {}),
    "taper": (home([[giver(0, 10_000, benefits_in_kind={2025: 5_000}, private_pension_income={2025: 108_000})]]), 2025, P, {}),
    "hicbc": (home([[giver(0, 5_000, age=56, benefits_in_kind={2025: 5_000}, private_pension_income={2025: 62_000}),
                     {"age": {2024: 8}}, {"age": {2024: 6}}]]), 2025, [*P, "CB_HITC", *B], {}),
    "fall_and_rise25": (home([[giver(0, 5_000, employment_income={2024: 60_000, 2025: 0, 2026: 60_000})]]), 2025, P, {}),
    "fall_and_rise26": (home([[giver(0, 5_000, employment_income={2024: 60_000, 2025: 0, 2026: 60_000})]]), 2026, P, {}),
    "pay_10000_pension_4000": (home([[giver(10_000, employee_pension_contributions={2025: 4_000})]]), 2025, P, {}),
    "uc_trade": (home([[giver(0, 5_000, self_employment_income={2025: 12_000}), {"age": {2024: 5}}]]), 2025,
                 [*P, "uc_individual_earned_income_before_mif", "uc_gross_employed_earnings", "universal_credit"], {}),
    "uc_smp": (home([[giver(0, 7_000, statutory_maternity_pay_received={2025: 6_000}, miscellaneous_income={2025: 3_000}),
                      {"age": {2024: 1}}]]), 2025,
               [*P, "uc_individual_earned_income_before_mif", "uc_gross_employed_earnings", "universal_credit"], {}),
    "tc_couple": (home([[giver(0, 10_000, first=2016), {"age": {2016: 35}, "employment_income": {2016: 15_000, 2017: 15_000}},
                         {"age": {2016: 5}}]], years=(2016,),
                       unit={"would_claim_uc": {2016: False}}), 2017, [*P, *B], {}),
    "hb_pensioner": (home([[giver(4_000, 6_000, age=70, benefits_in_kind={2025: 3_000}, private_pension_income={2025: 15_000})]],
                          house={"rent": {2024: 9_000}, "tenure_type": {2024: "RENT_PRIVATELY"}}), 2025, [*P, *B], {}),
    "loss_cap": (home([[giver(0, 35_000, private_pension_income={2025: 240_000}, trading_loss={2025: 100_000})]]), 2025,
                 [*P, "income_tax_relief_cap"], {}),
    "net_pay_override": (home([[{"age": {2024: 35}, "payroll_giving": {2024: 35_000},
                                 "taxable_employment_income": {2024: 300_000, 2025: 300_000}, "trading_loss": {2025: 100_000}}]]), 2025,
                         [*P, "income_tax_relief_cap"], {}),
    "two_homes_other_enters": (home([[giver(0, 10_000, benefits_in_kind={2025: 5_000}, private_pension_income={2025: 108_000})],
                                     [{"age": {2024: 40}, "employment_income": {2025: 30_000}, "payroll_giving": {2025: 250}}]]), 2025, P, {}),
    "two_homes_other_silent": (home([[giver(0, 10_000, benefits_in_kind={2025: 5_000}, private_pension_income={2025: 108_000})],
                                     [{"age": {2024: 40}, "employment_income": {2025: 30_000}}]]), 2025, P, {}),
    "couple_other_enters": (home([[giver(0), giver(30_000, payroll_giving={2025: 250})]]), 2025, P, {}),
    "couple_both_carry": (home([[giver(0), giver(30_000, 250)]]), 2025, P, {}),
    "entry_two_years24": (home([[giver(0, payroll_giving={"year:2024:2": 250}, employment_income={2024: 0})]]), 2024, P, {}),
    "entry_two_years25": (home([[giver(0, payroll_giving={"year:2024:2": 250}, employment_income={2024: 0})]]), 2025, P, {}),
    "entry_now_no_pay": (home([[giver(0, payroll_giving={2025: 250}, benefits_in_kind={2025: 1_000})]]), 2025, P, {}),
    "entry_now_above_pay": (home([[giver(100, payroll_giving={2025: 250}, benefits_in_kind={2025: 1_000})]]), 2025, P, {}),
    "loan_return": (home([[giver(0, 10_000, files_tax_return={2024: True}, student_loan_plan={2024: "PLAN_2"},
                                 in_plan_2_course_period={2024: False}, self_employment_income={2025: 40_000},
                                 benefits_in_kind={2025: 3_000})]]), 2025,
                    [*P, "student_loan_repayment", "plan_2_interest_rate"], {}),
    "loan_unanswered": (home([[giver(0, 10_000, student_loan_plan={2024: "PLAN_2"}, self_employment_income={2025: 40_000},
                                     benefits_in_kind={2025: 3_000})]]), 2025,
                        [*P, "student_loan_repayment", "plan_2_interest_rate"], {}),
    "childcare": (home([[giver(0, 10_000, self_employment_income={2025: 20_000}, private_pension_income={2025: 78_000},
                               benefits_in_kind={2025: 5_000}), {"age": {2024: 2}, "childcare_expenses": {2025: 5_000}}]]), 2025,
                  [*P, "tax_free_childcare"], {}),
    "mtr_low_pay": (home([[giver(1_000, 35_000)]]), 2025, [*P, "marginal_tax_rate"], {}),
    "penny_below": (home([[giver(34_999.99)]]), 2025, P, {}),
    "penny_above": (home([[giver(35_000.01)]]), 2025, P, {}),
    "negative_pay": (home([[giver(-500, 1_000, benefits_in_kind={2025: 2_000})]]), 2025, P, {}),
    "lsr": (home([[giver(8_000, 35_000)], [giver(30_000, 1_000)]]), 2025, [*P, "employment_income"],
            {"gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2025": 5_000},
             "gov.simulation.labor_supply_responses.income_elasticity": {"2025": -0.1},
             "gov.simulation.labor_supply_responses.substitution_elasticity": {"2025": 0.3}}),
}
for nation, year in (("SCOTLAND", 2015), ("WALES", 2020), ("NORTHERN_IRELAND", 2030)):
    if True:
        CASES[f"taper_{nation}_{year}"] = (home([[giver(0, 10_000, first=year - 1, benefits_in_kind={year: 5_000},
            private_pension_income={year: 108_000})]], region=nation, years=(year - 1,)), year, P, {})


def override(net, gift, **facts):
    return {"age": {2024: 35}, "taxable_employment_income": {2024: net, 2025: net}, "payroll_giving": gift, **facts}


LOSS = {"trading_loss": {2025: 100_000}}
CAP = [*P, "income_tax_relief_cap", "trade_loss_relief_against_general_income"]
LOAN = {"student_loan_plan": {2024: "PLAN_2"}}
CASES.update({
    "net_pay_gift_entered_2025": (home([[override(300_000, {2024: 35_000, 2025: 35_000}, **LOSS)]]), 2025, CAP, {}),
    "gross_pay_gift_carried": (home([[{"age": {2024: 35}, "employment_income": {2024: 335_000, 2025: 335_000}, "payroll_giving": {2024: 35_000}, **LOSS}]]), 2025, CAP, {}),
    "net_pay_entered_2025_only": (home([[{"age": {2024: 35}, "employment_income": {2024: 335_000}, "payroll_giving": {2024: 35_000},
                                   "taxable_employment_income": {2025: 300_000}, **LOSS}]]), 2025, CAP, {}),
    "net_pay_200k": (home([[override(200_000, {2024: 20_000}, **LOSS)]]), 2025, CAP, {}),
    "net_pay_loan": (home([[override(40_000, {2024: 5_000}, **LOAN)]]), 2025, [*P, "plan_2_interest_rate"], {}),
    "net_pay_loan_gift_entered": (home([[override(40_000, {2024: 5_000, 2025: 5_000}, **LOAN)]]), 2025, [*P, "plan_2_interest_rate"], {}),
    "three_homes_2026": (home([[giver(0, 10_000, employment_income={2024: 60_000, 2025: 0, 2026: 0}, benefits_in_kind={2024: 5_000}, private_pension_income={2024: 20_000})],
                                [{"age": {2024: 40}, "employment_income": {2024: 30_000}, "payroll_giving": {2026: 0}}],
                                [{"age": {2024: 40}, "employment_income": {2024: 30_000}}]]), 2026, P, {}),
    "three_homes_2026_silent": (home([[giver(0, 10_000, employment_income={2024: 60_000, 2025: 0, 2026: 0}, benefits_in_kind={2024: 5_000}, private_pension_income={2024: 20_000})],
                                [{"age": {2024: 40}, "employment_income": {2024: 30_000}}],
                                [{"age": {2024: 40}, "employment_income": {2024: 30_000}}]]), 2026, P, {}),
})


@pytest.mark.parametrize("group", range(4))
def test_reader(group):
    out = []
    for name in list(CASES)[group::4]:
        situation, year, outputs, reform = CASES[name]
        line = []
        try:
            sim = Simulation(situation=situation, **({"reform": reform} if reform else {}))
        except Exception as e:
            out.append(f"{name} BUILD-STOP {type(e).__name__} {str(e)[:150]}")
            continue
        for output in outputs:
            try:
                got = np.round(np.asarray(sim.calculate(output, year), dtype=float), 4).tolist()
            except Exception as e:
                got = f"STOP {type(e).__name__} {str(e)[:120]}"
            line.append(f"{output}={got}")
        try:
            net = np.round(np.asarray(sim.calculate("household_net_income", year), dtype=float), 2).tolist()
        except Exception as e:
            net = f"STOP {type(e).__name__} {str(e)[:120]}"
        out.append(f"{name} {year} " + " ".join(line).replace("\n", " ") + f" net={net}")
    raise AssertionError("\n" + "\n".join("DIAG " + o for o in out))
