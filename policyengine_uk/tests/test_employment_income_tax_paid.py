"""Synthetic employment-tax observations for the earnings means tests."""

from copy import deepcopy

import pytest
from test_uc_employment_expenses import situation

from policyengine_uk import Simulation
from policyengine_uk.model_api import YEAR as YEAR_PERIOD
from policyengine_uk.model_api import BenUnit, Reform, Variable

YEAR = 2024
PAY = 55_000
PAYE = 9_432
GIFT_AID = 8_000
INPUT = "employment_income_tax_paid"
EARNINGS = (
    "uc_earned_income",
    "housing_benefit_net_earnings",
    "income_support_net_earnings",
)
APPLICABLE_INCOME = (
    "housing_benefit_applicable_income",
    "income_support_applicable_income",
)


def employment_situation(*, couple=False, **inputs):
    employee = {"age": 40, "employment_income": PAY}
    people = {"worker": {**employee, **inputs}}
    if couple:
        people["partner"] = employee
    return situation(people, benunit={"would_claim_uc": False})


def amount(simulation, variable, year=YEAR):
    return float(simulation.calculate(variable, year)[0])


@pytest.fixture(scope="module")
def same_payroll():
    inputs = {INPUT: PAYE}
    control = Simulation(situation=employment_situation(**inputs))
    gift = Simulation(situation=employment_situation(gift_aid=GIFT_AID, **inputs))
    return control, gift


@pytest.mark.parametrize("variable", EARNINGS)
def test_self_assessment_gift_aid_preserves_reported_payroll(same_payroll, variable):
    control, gift = same_payroll
    # £37,700 at 20% and £4,730 at 40% with the unchanged PAYE code.
    # The Self Assessment claim shifts £4,730 to the basic rate after payroll.
    assert amount(control, "income_tax") == pytest.approx(PAYE, abs=0.04)
    assert amount(gift, "income_tax") == pytest.approx(8_486, abs=0.04)
    assert amount(gift, "national_insurance") == pytest.approx(3_110.60, abs=0.04)
    assert amount(control, variable) == pytest.approx(42_457.40, abs=0.04)
    assert amount(gift, variable) == pytest.approx(42_457.40, abs=0.04)


def test_reported_payroll_reaches_legacy_applicable_income(same_payroll):
    control, gift = same_payroll
    for variable in APPLICABLE_INCOME:
        assert amount(control, variable) > 40_000
        assert amount(gift, variable) == pytest.approx(
            amount(control, variable), abs=0.04
        )


def test_observations_are_person_and_year_specific():
    no_reports = employment_situation(couple=True)
    for group in no_reports.values():
        for entity in group.values():
            for value in entity.values():
                if isinstance(value, dict):
                    value.update({2023: value[YEAR], 2025: value[YEAR]})

    reports = deepcopy(no_reports)
    # One earner reports in the adjacent years, including a genuine zero.
    # The other earner has no observation in the same person array.
    reports["people"]["worker"][INPUT] = {2023: 9_000, 2025: 0}
    control = Simulation(situation=no_reports)
    reported = Simulation(situation=reports)
    for year, observation in ((2023, 9_000), (2024, -1), (2025, 0)):
        assert reported.calculate(INPUT, year).tolist() == [observation, -1]
    for year, earnings_increase in ((2023, 432), (2024, 0), (2025, PAYE)):
        assert amount(control, "income_tax", year) == pytest.approx(PAYE, abs=0.04)
        for variable in ("income_tax", "national_insurance"):
            assert reported.calculate(variable, year) == pytest.approx(
                control.calculate(variable, year), abs=0.04
            )
        for variable in EARNINGS + APPLICABLE_INCOME:
            assert amount(reported, variable, year) - amount(
                control, variable, year
            ) == pytest.approx(earnings_increase, abs=0.04)


def test_reported_payroll_changes_final_universal_credit():
    # In 2024 the standard and child amounts total (£393.45 + £287.92) * 12.
    # The family owns its home outright, so the work allowance is £673 * 12.
    family = situation(
        {"worker": {"age": 40, "employment_income": 17_570}, "child": {"age": 5}}
    )
    reported = deepcopy(family)
    reported["people"]["worker"][INPUT] = {YEAR: 800}

    # £5,000 above the thresholds gives £1,000 tax and £400 Class 1 NI.
    # The £800 payroll report leaves £200 more income subject to the 55% taper.
    for facts, net, award in ((family, 16_170, 3_724.74), (reported, 16_370, 3_614.74)):
        sim = Simulation(situation=facts)
        assert amount(sim, "universal_credit") == pytest.approx(award, abs=0.01)
        assert amount(sim, "is_uc_eligible")
        assert amount(sim, "claims_universal_credit")
        assert not amount(sim, "claims_uc_at_legacy_closure")
        assert not amount(sim, "legacy_benefits_closed")
        assert not amount(sim, "uc_mif_applies")
        assert amount(sim, "income_tax") == pytest.approx(1_000, abs=0.01)
        assert amount(sim, "national_insurance") == pytest.approx(400, abs=0.01)
        assert amount(sim, "uc_individual_earned_income_before_mif") == pytest.approx(
            net, abs=0.01
        )
        assert amount(sim, "uc_work_allowance") == 8_076
        assert amount(sim, "uc_earned_income") == pytest.approx(net - 8_076, abs=0.01)
        assert amount(sim, "uc_maximum_amount") == pytest.approx(8_176.44, abs=0.01)
        assert amount(sim, "uc_income_reduction") == pytest.approx(
            (net - 8_076) * 0.55, abs=0.01
        )
        assert amount(sim, "universal_credit_pre_benefit_cap") == pytest.approx(
            award, abs=0.01
        )
        assert amount(sim, "uc_benefit_cap_reduction_after_floor") == 0
        assert amount(sim, "uc_deductions") == 0


def test_reported_payroll_changes_continuing_housing_benefit():
    # The benefit report identifies a continuing claim. The model computes the award.
    family = employment_situation(
        employment_income=17_570, weekly_hours=25, housing_benefit_reported=3_000
    )
    family["households"]["household"].update(
        tenure_type={YEAR: "RENT_FROM_COUNCIL"}, rent={YEAR: 10_400}
    )
    reported = deepcopy(family)
    reported["people"]["worker"][INPUT] = {YEAR: 800}

    # Deduct £400 NI and either £1,000 estimated tax or £800 reported tax.
    # After the £5 weekly disregard, 65% of income above £90.50 a week
    # reduces the £200 weekly rent award.
    for facts, net in ((family, 16_170), (reported, 16_370)):
        sim = Simulation(situation=facts)
        income = net - 5 * 52
        award = 10_400 - 0.65 * (income - 90.50 * 52)
        assert amount(sim, "housing_benefit") == pytest.approx(award, abs=0.01)
        assert amount(sim, "housing_benefit_eligible")
        assert amount(sim, "would_claim_housing_benefit")
        assert not amount(sim, "claims_universal_credit")
        assert not amount(sim, "legacy_benefits_closed")
        assert not amount(sim, "housing_benefit_on_passporting_benefit")
        assert amount(sim, "income_tax") == pytest.approx(1_000, abs=0.01)
        assert amount(sim, "national_insurance") == pytest.approx(400, abs=0.01)
        assert amount(sim, "housing_benefit_net_earnings") == pytest.approx(
            net, abs=0.01
        )
        assert amount(sim, "housing_benefit_applicable_income") == pytest.approx(
            income, abs=0.01
        )
        assert amount(sim, "housing_benefit_pre_benefit_cap") == pytest.approx(
            award, abs=0.01
        )
        assert amount(sim, "housing_benefit_benefit_cap_reduction") == 0


def test_reported_payroll_changes_continuing_income_support():
    family = situation(
        {
            "worker": {
                "age": 40,
                "employment_income": 4_000,
                "weekly_hours": 6,
                "income_support_reported": 1_500,
            },
            "child": {"age": 2},
        },
        benunit={"would_claim_uc": False},
    )
    reported = deepcopy(family)
    reported["people"]["worker"][INPUT] = {YEAR: 200}

    # Payroll withheld £200 despite zero annual liability. Income Support
    # disregards £20 a week for the lone parent and tapers pound for pound.
    for facts, net in ((family, 4_000), (reported, 3_800)):
        sim = Simulation(situation=facts)
        income = net - 20 * 52
        award = 90.50 * 52 - income
        assert amount(sim, "income_support") == award
        assert amount(sim, "income_support_eligible")
        assert amount(sim, "would_claim_IS")
        assert not amount(sim, "claims_universal_credit")
        assert not amount(sim, "legacy_benefits_closed")
        assert amount(sim, "income_tax") == 0
        assert amount(sim, "national_insurance") == 0
        assert amount(sim, "income_support_net_earnings") == net
        assert amount(sim, "income_support_applicable_income") == income
        assert amount(sim, "income_support_entitlement") == award


def continuing_claim(benefit, wages, pension, report):
    worker = {
        "age": 40,
        "employment_income": wages,
        "private_pension_income": pension,
        "weekly_hours": 6,
    }
    if report is not None:
        worker[INPUT] = report
    if benefit == "income_support":
        worker["income_support_reported"] = 1_500
        family = situation(
            {"worker": worker, "child": {"age": 2}},
            benunit={"would_claim_uc": False},
        )
    else:
        family = employment_situation(**worker, housing_benefit_reported=3_000)
        family["households"]["household"].update(
            tenure_type={YEAR: "RENT_FROM_COUNCIL"}, rent={YEAR: 10_400}
        )
    return Simulation(situation=family)


def test_pension_preserves_capped_disregard_and_income_support():
    # All £500 of wages fall within the lone parent's £20 weekly disregard.
    for report in (None, 0, 100):
        sim = continuing_claim("income_support", 500, 2_000, report)
        assert amount(sim, "income_support") == 90.50 * 52 - 2_000
        assert amount(sim, "income_support_applicable_income") == 2_000
        # The report comes off the wages, and the disregard covers the rest.
        net = 500 - (report or 0)
        assert amount(sim, "income_support_net_earnings") == net
        assert amount(sim, "income_support_earnings_disregard") == net


def test_pension_preserves_capped_disregard_and_housing_benefit():
    # All £200 of wages fall within the single tenant's £5 weekly disregard.
    award = 10_400 - 0.65 * (6_000 - 90.50 * 52)
    for report in (None, 0, 100):
        sim = continuing_claim("housing_benefit", 200, 6_000, report)
        assert amount(sim, "housing_benefit") == pytest.approx(award, abs=0.01)
        assert amount(sim, "housing_benefit_applicable_income") == 6_000
        # The report comes off the wages, and the disregard covers the rest.
        net = 200 - (report or 0)
        assert amount(sim, "housing_benefit_net_earnings") == net
        assert amount(sim, "housing_benefit_applicable_income_disregard") == net


@pytest.mark.parametrize(
    "benefit, maintenance, income, award",
    [
        ("income_support", 2_000, 2_000, 2_706),
        # HB disregards £15 a week of maintenance for families with children.
        ("housing_benefit", 6_780, 6_000, 9_558.90),
    ],
)
def test_payroll_cannot_reduce_maintenance(benefit, maintenance, income, award):
    # Half the personal pension contributions already exhaust the wages.
    for report in (0, 100):
        family = situation(
            {
                "parent": {
                    "age": 40,
                    "employment_income": 500,
                    "personal_pension_contributions": 1_000,
                    "spousal_maintenance_income": maintenance,
                    f"{benefit}_reported": 1_500,
                    INPUT: report,
                },
                "child": {"age": 2},
            },
            benunit={"would_claim_uc": False},
        )
        if benefit == "housing_benefit":
            family["households"]["household"].update(
                tenure_type={YEAR: "RENT_FROM_COUNCIL"}, rent={YEAR: 10_400}
            )
        sim = Simulation(situation=family)
        assert amount(sim, f"{benefit}_net_earnings") == 0
        assert (
            amount(sim, f"{benefit}_applicable_income"),
            amount(sim, benefit),
        ) == pytest.approx((income, award), abs=0.01)


def test_savings_credit_only_keeps_the_housing_benefit_earnings_disregard():
    year = 2026
    for report in (0, 100):
        family = situation(
            {
                "parent": {
                    "age": 78,
                    "employment_income": 1_200,
                    INPUT: report,
                    "iidb": 12_162.80,
                    "spousal_maintenance_income": 4_600,
                    "state_pension": 0,
                },
                "child": {"age": 8},
            },
            year=year,
        )
        family["households"]["household"].update(
            tenure_type={year: "RENT_FROM_COUNCIL"}, rent={year: 7_800}
        )
        sim = Simulation(situation=family)
        assert amount(sim, "in_receipt_of_savings_credit_only", year)
        assert amount(sim, "pension_credit_income", year) == pytest.approx(
            16_922.80, abs=0.01
        )
        assert amount(sim, "pension_credit", year) == pytest.approx(538.76, abs=0.01)
        # Pension Credit already disregarded £20 a week from the same wages.
        assert amount(sim, "pension_credit_earnings_disregard", year) == 1_040
        assert amount(sim, "housing_benefit_applicable_income_disregard", year) == 1_200
        assert amount(sim, "housing_benefit_applicable_income", year) == pytest.approx(
            16_521.56, abs=0.01
        )
        # Below the applicable amount, (256 + 87.88 for the child) x 52 =
        # 17,881.76, so Housing Benefit meets the whole rent.
        assert amount(sim, "housing_benefit", year) == pytest.approx(7_800, abs=0.01)


def test_negative_tax_estimate_cannot_offset_a_partners_report():
    year = 2026
    # Without a qualifying report the two estimates still offset each
    # other. At £17,570, deduct £400 NI and £1,000 - £703 in estimated tax.
    # The claimant's estimate is supplied: since the Child Benefit charge falls
    # only on the couple, no earner outside it can take the charge over and
    # leave the claimant a negative estimate.
    for wages, report, partner_estimate, before_disregard in (
        (500, 0, 0, 500),
        (500, 100, 0, 400),
        (17_570, -1, 1_000, 16_873),
    ):
        estimate = "legacy_means_test_deducted_income_tax"
        family = situation(
            {
                "claimant": {
                    "age": 64,
                    "savings_interest_income": 70_000,
                    estimate: -703,
                },
                "partner": {
                    "age": 62,
                    "employment_income": wages,
                    INPUT: report,
                    estimate: partner_estimate,
                },
                "excluded": {"age": 44, "employment_income": 80_000},
                "child": {"age": 5},
            },
            year=year,
            benunit={"would_claim_uc": False, "claims_all_entitled_benefits": True},
        )
        family["households"]["household"].update(
            tenure_type={year: "RENT_PRIVATELY"},
            rent={year: 9_000},
            council_tax={year: 1_500},
        )
        sim = Simulation(situation=family)
        assert sim.calculate("is_claimant_or_partner", year).tolist() == [
            True,
            True,
            False,
            False,
        ]
        assert amount(sim, "legacy_means_test_deducted_income_tax", year) == -703
        for income, disregard in (
            (
                "housing_benefit_applicable_income",
                "housing_benefit_applicable_income_disregard",
            ),
            ("income_support_applicable_income", "income_support_earnings_disregard"),
        ):
            ignored = amount(sim, disregard, year)
            if wages == 500:
                assert ignored == wages - report
            assert amount(sim, income, year) == pytest.approx(
                before_disregard - ignored, abs=0.01
            )


@pytest.mark.parametrize(
    "benefit,wages", [("income_support", 3_000), ("housing_benefit", 6_000)]
)
@pytest.mark.parametrize("pension", [0, 1_000, 2_000])
def test_higher_payroll_tax_never_reduces_legacy_awards(benefit, wages, pension):
    incomes, awards = [], []
    for report in (0, 100, 200):
        sim = continuing_claim(benefit, wages, pension, report)
        awards.append(amount(sim, benefit))
        incomes.append(amount(sim, f"{benefit}_applicable_income"))
    assert incomes == sorted(incomes, reverse=True)
    assert awards == sorted(awards)
    if pension == 0:
        assert awards[-1] > awards[0]


def test_uc_report_preserves_trade_tax_and_national_insurance():
    profit = 20_000
    observed = 7_000
    facts = {"self_employment_income": profit, "uc_is_in_startup_period": True}
    control = Simulation(situation=employment_situation(**facts))
    reported = Simulation(situation=employment_situation(**facts, **{INPUT: observed}))
    trade_tax = amount(control, "uc_income_tax_on_trade")
    trade_ni = amount(control, "uc_national_insurance_on_trade")
    assert trade_tax > 0
    assert trade_ni > 0
    assert amount(reported, "uc_income_tax_on_trade") == trade_tax
    assert amount(reported, "uc_national_insurance_on_trade") == trade_ni
    for variable in (
        "income_tax",
        "national_insurance",
        *EARNINGS[1:],
        *APPLICABLE_INCOME,
    ):
        assert amount(reported, variable) == amount(control, variable)
    class_1 = amount(control, "ni_class_1_employee")
    assert amount(reported, "uc_earned_income") == pytest.approx(
        PAY - observed - class_1 + profit - trade_tax - trade_ni, abs=0.04
    )


def test_statutory_sick_pay_uses_each_programmes_earnings_definition():
    sick_pay = 2_000
    observed = 7_000
    control = Simulation(situation=employment_situation(statutory_sick_pay=sick_pay))
    reported = Simulation(
        situation=employment_situation(statutory_sick_pay=sick_pay, **{INPUT: observed})
    )
    net = PAY + sick_pay - observed - amount(control, "ni_class_1_employee")
    for variable in EARNINGS[:2]:
        assert amount(reported, variable) == pytest.approx(net, abs=0.04)
    hb = "housing_benefit_applicable_income"
    assert amount(reported, hb) - amount(control, hb) == pytest.approx(
        amount(control, "income_tax") - observed, abs=0.04
    )
    # Income Support separately attributes deductions against sick pay.
    for variable in ("income_support_net_earnings", "income_support_applicable_income"):
        assert amount(reported, variable) == amount(control, variable)


def test_payroll_report_leaves_the_tax_on_a_pension_in_place():
    pension = 4_000
    observed = 7_000
    control = Simulation(situation=employment_situation(private_pension_income=pension))
    reported = Simulation(
        situation=employment_situation(
            private_pension_income=pension, **{INPUT: observed}
        )
    )
    assert amount(reported, "uc_unearned_income") == pension
    net = PAY - observed - amount(control, "ni_class_1_employee")
    assert amount(reported, "income_tax") == amount(control, "income_tax")
    for variable in EARNINGS:
        assert amount(reported, variable) == pytest.approx(net, abs=0.04)
    # The £7,000 replaces the £9,432 due on the pay. The £1,600 due on the
    # pension, 40% of £4,000, still comes off, so income rises by £2,432.
    for variable in APPLICABLE_INCOME:
        assert amount(reported, variable) - amount(control, variable) == pytest.approx(
            PAYE - observed, abs=0.04
        )


def test_uc_report_replaces_the_full_non_trade_estimate():
    facts = {"miscellaneous_income": 4_000}
    control = Simulation(situation=employment_situation(**facts))
    reported = Simulation(situation=employment_situation(**facts, **{INPUT: 7_000}))
    assert amount(control, "taxable_miscellaneous_income") > 0
    # UC reg 55(5)(b): £7,000 replaces the entire estimate, including
    # the £1,600 attributed to £4,000 of other earnings at 40%.
    assert amount(reported, "uc_earned_income") - amount(
        control, "uc_earned_income"
    ) == pytest.approx(PAYE + 1_600 - 7_000, abs=0.01)


def test_reported_payroll_reaches_pension_age_housing_benefit():
    control = Simulation(situation=employment_situation(age=70))
    reported = Simulation(situation=employment_situation(age=70, **{INPUT: 7_000}))
    assert amount(reported, "housing_benefit_pension_age_regulations_apply")
    for variable in (
        "housing_benefit_net_earnings",
        "housing_benefit_applicable_income",
    ):
        assert amount(reported, variable) - amount(control, variable) == pytest.approx(
            PAYE - 7_000, abs=0.04
        )


@pytest.mark.parametrize(
    "trust,change",
    [
        # A trust worth £9,000: the council disregards the £5,000 in the private
        # pension, and the tax on it, 20% of £5,000, is not deducted.
        (
            {
                "private_pension_income": 25_000,
                "part_2_capital_income_in_private_pension": 5_000,
                "part_2_capital_value": 9_000,
            },
            -5_000 + 1_000,
        ),
        # A trust worth £12,000: the council counts the £5,000 of interest and
        # deducts the tax on it, 20% of £5,000 less the £1,000 savings allowance.
        (
            {
                "private_pension_income": 20_000,
                "savings_interest_income": 5_000,
                "part_2_capital_value": 12_000,
            },
            5_000 - 800,
        ),
    ],
)
def test_payroll_report_and_a_partners_trust_income_adjust_housing_benefit_separately(
    trust, change
):
    # HB (SPC) Regs 2006 reg 33(12) and Sch 5 paras 22 and 24. The partner's
    # £1,200 payroll report replaces their £1,486 estimate, 20% of £20,000 less
    # the £12,570 allowance, and leaves the tax on the pensioner's trust alone.
    report = 1_200
    income = {}
    for tagged in (False, True):
        for observed in (-1, report):
            pensioner = {"age": 72, **trust}
            if tagged:
                pensioner["part_2_capital_income"] = 5_000
            else:
                pensioner.pop("part_2_capital_income_in_private_pension", None)
            family = situation(
                {
                    "pensioner": pensioner,
                    "partner": {
                        "age": 70,
                        "employment_income": 20_000,
                        INPUT: observed,
                    },
                },
                # Unmarried, so no Marriage Allowance moves tax between them.
                benunit={
                    "would_claim_uc": False,
                    "would_claim_pc": False,
                    "is_married": False,
                },
            )
            sim = Simulation(situation=family)
            assert sim.calculate("is_claimant_or_partner", YEAR).all()
            assert amount(sim, "housing_benefit_pension_age_regulations_apply")
            assert sim.calculate("legacy_means_test_deducted_income_tax", YEAR)[
                1
            ] == pytest.approx(1_486, abs=0.04)
            income[tagged, observed] = amount(sim, "housing_benefit_applicable_income")

    base = income[False, -1]
    assert income[True, -1] - base == pytest.approx(change, abs=0.04)
    assert income[False, report] - base == pytest.approx(1_486 - report, abs=0.04)
    assert income[True, report] - base == pytest.approx(
        change + 1_486 - report, abs=0.04
    )


def test_northern_ireland_legacy_earnings_keep_the_existing_estimates():
    no_report = employment_situation()
    no_report["households"]["household"]["region"][YEAR] = "NORTHERN_IRELAND"
    control = Simulation(situation=no_report)
    with_report = deepcopy(no_report)
    with_report["people"]["worker"][INPUT] = {YEAR: 7_000}
    reported = Simulation(situation=with_report)
    for variable in EARNINGS[1:] + APPLICABLE_INCOME:
        assert amount(reported, variable) == amount(control, variable)
    assert amount(reported, "uc_earned_income") - amount(
        control, "uc_earned_income"
    ) == pytest.approx(PAYE - 7_000, abs=0.04)


def test_council_tax_reduction_keeps_its_legacy_tax_inputs(same_payroll):
    _, reported = same_payroll
    control = Simulation(situation=employment_situation(gift_aid=GIFT_AID))
    assert amount(reported, "legacy_means_test_deducted_income_tax") == pytest.approx(
        8_486, abs=0.04
    )
    assert amount(reported, "council_tax_reduction_net_earnings") == pytest.approx(
        43_403.40, abs=0.04
    )
    for variable in (
        "legacy_means_test_deducted_income_tax",
        "council_tax_reduction_net_earnings",
        "council_tax_reduction_applicable_income",
    ):
        assert amount(reported, variable) == amount(control, variable)


@pytest.mark.parametrize(
    "region,estimated", [("WALES", 16_170), ("SCOTLAND", 16_193.06)]
)
def test_working_age_council_tax_reduction_follows_uc_earnings(region, estimated):
    family = situation(
        {"worker": {"age": 40, "employment_income": 17_570}, "child": {"age": 5}}
    )
    family["households"]["household"]["region"][YEAR] = region
    for report, expected in ((-1, estimated), (800, 16_370)):
        family["people"]["worker"][INPUT] = {YEAR: report}
        sim = Simulation(situation=family)
        assert amount(sim, "council_tax_reduction_working_age_has_universal_credit")
        earnings = amount(sim, "council_tax_reduction_working_age_person_earned_income")
        assert earnings == amount(sim, "uc_individual_earned_income_before_mif")
        assert earnings == pytest.approx(expected, abs=0.01)


# Oxford bands a 2025 applicant with Universal Credit on Appendix 3's income.
# Before April 2025 the model uses the income these tests check. The cases with
# an award switch Appendix 3 off in 2025 to reach it with the 2025-26 rates.
# Appendix 3 leaves out applicants without an award, so their cases give the
# same result under the unreformed 2025 rules.
APPENDIX_3_OFF = {
    "gov.local_authorities.oxford.council_tax_reduction.universal_credit.in_effect": {
        "2025": False
    }
}


def oxford_2025(people, housing=0, reform=APPENDIX_3_OFF):
    family = situation(
        people,
        year=2025,
        benunit={
            "claims_all_entitled_benefits": True,
            "uc_housing_costs_element": housing,
            "uc_deduction_rate": 0,
        },
    )
    family["households"]["household"].update(
        region={2025: "SOUTH_EAST"},
        country={2025: "ENGLAND"},
        local_authority={2025: "OXFORD"},
        council_tax={2025: 1_800},
        savings={2025: 0},
    )
    return Simulation(situation=family, reform=deepcopy(reform))


def oxford_awards(sim):
    # With Appendix 3 off the model counts UC but excludes Child Benefit for
    # banding. The 2025-26 bands give 100% up to £500 a week and 75% to £575.
    income = amount(sim, "council_tax_reduction_applicable_income", 2025)
    return (
        amount(sim, "universal_credit", 2025),
        income,
        amount(sim, "oxford_council_tax_reduction", 2025),
    )


def test_oxford_without_appendix_3_deducts_the_payroll_tax_used_for_uc():
    # A £400 increase in withholding raises UC by £220 and lowers income by £180.
    for report, uc, band_income in (
        (966, 7_631.74, 24_771.34),
        (1_366, 7_851.74, 24_591.34),
    ):
        sim = oxford_2025(
            {
                "parent": {
                    "age": 35,
                    "employment_income": 20_000,
                    "employee_pension_contributions": 2_600,
                    INPUT: report,
                },
                "younger": {"age": 3},
                "older": {"age": 5},
            }
        )
        assert oxford_awards(sim) == pytest.approx((uc, band_income, 1_800), abs=0.01)


@pytest.mark.parametrize(
    "report,uc,band_income,reform",
    [
        (200, 0, 29_785.60, APPENDIX_3_OFF),
        (200, 0, 29_785.60, None),
        (400, 71.44, 29_657.04, APPENDIX_3_OFF),
    ],
)
def test_oxford_uses_payroll_even_when_earnings_taper_uc_to_nil(
    report, uc, band_income, reform
):
    sim = oxford_2025(
        {
            "parent": {"age": 35, "employment_income": 31_500, INPUT: report},
            "younger": {"age": 3},
            "older": {"age": 5},
        },
        reform=reform,
    )
    # Class 1 is £1,514.40 in both cases. Only the reported tax and UC vary.
    assert (
        *oxford_awards(sim),
        amount(sim, "council_tax_reduction_tax_deduction", 2025),
    ) == pytest.approx((uc, band_income, 1_350, 1_514.40 + report), abs=0.01)


@pytest.mark.parametrize("reform", [None, APPENDIX_3_OFF])
@pytest.mark.parametrize(
    "report,potential_uc,band_income",
    [(6_080, 0, 29_885.60), (6_120, 13.44, 29_845.60)],
)
def test_oxford_keeps_payroll_when_family_forgoes_uc_for_tax_free_childcare(
    report, potential_uc, band_income, reform
):
    sim = oxford_2025(
        {
            "parent": {"age": 35, "employment_income": 38_000, INPUT: report},
            "younger": {"age": 3, "childcare_expenses": 100},
            "older": {"age": 5},
        },
        reform=reform,
    )
    # The £20 top-up is worth more than either potential UC award.
    maximum = amount(sim, "uc_maximum_amount", 2025)
    reduction = amount(sim, "uc_income_reduction", 2025)
    assert max(0, maximum - reduction) == pytest.approx(potential_uc, abs=0.01)
    assert sim.calculate("tax_free_childcare", 2025).sum() == 20
    assert (
        *oxford_awards(sim),
        amount(sim, "council_tax_reduction_tax_deduction", 2025),
    ) == pytest.approx((0, band_income, 1_350, 2_034.40 + report), abs=0.01)


@pytest.mark.parametrize(
    "year,pay,report,class_1,income,reduction",
    [
        # 32,000 - 200 - 1,554.40 = 30,245.60, 581.65 a week: 50% to 650.
        # The model's own tax of 3,886 would give 26,559.60 and 1,350.
        (2025, 32_000, 200, 1_554.40, 30_245.60, 900),
        # 33,000 - 200 - 1,634.40 = 31,165.60, 599.34 a week: 25% to 660.
        # The model's own tax of 4,086 would give 27,279.60 and 1,350.
        (2026, 33_000, 200, 1_634.40, 31_165.60, 450),
    ],
)
def test_oxford_uses_payroll_without_an_award_in_every_scheme_year(
    year, pay, report, class_1, income, reduction
):
    # A lone parent whose earnings taper Universal Credit to nil. Oxford's
    # paragraph 18 takes income tax and Class 1 off pay in both schemes.
    family = situation(
        {
            "parent": {"age": 35, "employment_income": pay, INPUT: report},
            "younger": {"age": 3},
            "older": {"age": 5},
        },
        year=year,
        benunit={"claims_all_entitled_benefits": True, "uc_housing_costs_element": 0},
    )
    family["households"]["household"].update(
        region={year: "SOUTH_EAST"},
        country={year: "ENGLAND"},
        local_authority={year: "OXFORD"},
        council_tax={year: 1_800},
        savings={year: 0},
    )
    sim = Simulation(situation=family)
    assert amount(sim, "universal_credit", year) == 0
    assert [
        amount(sim, variable, year)
        for variable in (
            "council_tax_reduction_tax_deduction",
            "council_tax_reduction_applicable_income",
            "oxford_council_tax_reduction",
        )
    ] == pytest.approx([report + class_1, income, reduction], abs=0.01)


@pytest.mark.parametrize("report", [0, 100])
def test_oxford_payroll_cannot_reduce_a_partners_income(report):
    sim = oxford_2025(
        {
            "worker": {"age": 35, "employment_income": 17_570, INPUT: 1_000},
            "partner": {
                "age": 36,
                "employment_income": 500,
                "personal_pension_contributions": 1_000,
                INPUT: report,
            },
        },
        housing=10_200,
    )
    # Oxford deducts half the partner's pension contributions, exhausting pay.
    assert oxford_awards(sim) == pytest.approx((8_843.70, 25_013.70, 1_800), abs=0.01)


class earnings_after_a_branch_payroll_report(Variable):
    label = "Test earnings after a branch payroll report"
    value_type = float
    entity = BenUnit
    definition_period = YEAR_PERIOD

    def formula(benunit, period):
        branch = benunit.simulation.get_branch("observe_payroll")
        # Evaluate the estimate before the branch receives the report. An
        # input written inside a formula uses Core's branch invalidation.
        branch.calculate("uc_earned_income", period)
        branch.set_input(INPUT, period, [PAYE - 1_000])
        return branch.calculate("uc_earned_income", period)


class AddBranchPayrollProbe(Reform):
    def apply(self):
        self.add_variable(earnings_after_a_branch_payroll_report)


def test_payroll_report_refreshes_branch_earnings_inside_a_formula():
    sim = Simulation(situation=employment_situation())
    sim.apply_reform(AddBranchPayrollProbe)
    control = amount(sim, "uc_earned_income")
    assert amount(sim, "earnings_after_a_branch_payroll_report") == pytest.approx(
        control + 1_000, abs=0.04
    )
    assert amount(sim, "uc_earned_income") == control


def test_basic_rate_reform_changes_the_estimate_but_not_a_payroll_report():
    # A one percentage point rise on £37,700 adds £377 to final tax.
    # A qualifying report still describes the original payroll deduction.
    reform = {"gov.hmrc.income_tax.rates.uk[0].rate": {"2024-01-01.2100-12-31": 0.21}}
    baseline = Simulation(situation=employment_situation())
    estimate = Simulation(situation=employment_situation(), reform=deepcopy(reform))
    reported = Simulation(
        situation=employment_situation(**{INPUT: PAYE}), reform=deepcopy(reform)
    )

    assert amount(baseline, "income_tax") == pytest.approx(PAYE, abs=0.04)
    for simulation in (estimate, reported):
        assert amount(simulation, "income_tax") == pytest.approx(PAYE + 377, abs=0.04)
    assert amount(estimate, INPUT) == -1
    assert amount(reported, INPUT) == PAYE
    for variable in EARNINGS:
        original = amount(baseline, variable)
        assert amount(estimate, variable) == pytest.approx(original - 377, abs=0.04)
        assert amount(reported, variable) == pytest.approx(original, abs=0.04)
