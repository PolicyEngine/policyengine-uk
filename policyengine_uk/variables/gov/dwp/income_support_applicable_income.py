from policyengine_uk.model_api import *
from policyengine_uk.utils.legacy_means_test_tax import TAXED_BUT_NOT_COUNTED_BENEFITS
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income._net_earnings import (
    legacy_applicable_income_tax,
)


class income_support_applicable_income(Variable):
    value_type = float
    entity = BenUnit
    label = "Relevant income for Income Support means test"
    documentation = (
        "The claimant's and partner's income for Income Support, including "
        "statutory sick, maternity and paternity pay, spousal maintenance, "
        "miscellaneous income outside Part 2 capital and "
        "tariff income from capital, less the income tax on that income, "
        "National Insurance, half of pension contributions, £10 a week of "
        "widowed parent's allowance and the Schedule 8 earnings disregard, "
        "which is capped at net earnings (income_support_earnings_disregard). "
        "Child maintenance is disregarded, and so are Carer's Allowance "
        "Supplement and the Scottish Carer Supplement. "
        "Income derived from capital, such "
        "as rent from property, interest and dividends, is treated as capital "
        "from the date it is due (regulation 48(4)) and disregarded as income "
        "(Schedule 9 paragraph 22); the capital counts through the capital "
        "limit and tariff income. Tax on that income is not deducted, as "
        "Schedule 9 paragraph 1 disregards tax only on income taken into "
        "account. Rent for letting part of the home stays income, less the "
        "paragraph 19 disregard. Rent from other premises whose value is "
        "disregarded (Schedule 10 paragraphs 2, 4 and 25 to 28) also stays "
        "income, but the model cannot identify those premises. In Great "
        "Britain, the model can use reported payroll tax for the pay of a "
        "person with no self-employment income or statutory sick or parental "
        "pay. The report is limited to their earnings after Class 1 National "
        "Insurance and the pension deduction. Their other counted income then "
        "bears the rest of the tax due on both, but no less than its tax "
        "without the pay and no more than the tax it adds on top of the pay. "
        "The regulations do not prescribe this split. Housing Benefit's "
        "documentation (housing_benefit_applicable_income) says how each of "
        "those taxes is worked out. For a person with a report the model "
        "leaves out tax on uncounted income, and charges such as the High "
        "Income Child Benefit Charge."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/8",
        "https://www.legislation.gov.uk/uksi/1987/1967/regulation/36",
        "https://www.legislation.gov.uk/uksi/1987/1967/regulation/38",
        "https://www.legislation.gov.uk/uksi/1987/1967/regulation/35",
        "https://www.legislation.gov.uk/uksi/1987/1967/regulation/40",
        "https://www.legislation.gov.uk/uksi/1987/1967/regulation/48",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/9/paragraph/1",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/9/paragraph/4",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/9/paragraph/15",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/9/paragraph/16",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/9/paragraph/19",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/9/paragraph/22",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/9/paragraph/73",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/9/paragraph/81",
    )

    def formula(benunit, period, parameters):
        # Members whose income counts: the claimant and partner (IS Regs 1987
        # reg 23(1)). The income of a child or young person in the claimant's
        # family "shall not be treated as the income or capital of the
        # claimant" (reg 23(2)). Anyone else in the benefit unit does not count
        # either.
        person = benunit.members
        members = person("is_claimant_or_partner", period)
        IS = parameters(period).gov.dwp.income_support
        INCOME_COMPONENTS = [
            "employment_income",
            "self_employment_income",
            "private_pension_income",
            "legacy_benefits_miscellaneous_income",
            "legacy_benefits_home_letting_income",
            # Employer statutory pay is other income (regs 35(2)(b), 40(1)).
            "statutory_sick_pay",
            "statutory_maternity_pay_received",
            "statutory_paternity_pay_received",
            # Reg 40 and Sch 9 para 15(3)(a): spousal maintenance is
            # non-earnings income, even when paid voluntarily. Child
            # maintenance (maintenance_income) is disregarded by para 73.
            "spousal_maintenance_income",
        ]
        bi = parameters(period).gov.contrib.ubi_center.basic_income
        if bi.interactions.include_in_means_tests:
            INCOME_COMPONENTS.append("basic_income")
        income = add_for_members(benunit, period, INCOME_COMPONENTS, members)
        income_tax = legacy_applicable_income_tax(
            benunit,
            period,
            parameters,
            IS.means_test.pension_contribution_deduction_rate,
            statutory_pay_is_earnings=False,
        )
        tax = income_tax + add_for_members(
            benunit, period, ["national_insurance"], members
        )
        income += add_for_members(benunit, period, ["social_security_income"], members)
        # IS Regs 1987 Sch 9 paras 81 and 88 disregard the Scottish carers'
        # two supplements, which social_security_income holds for income tax.
        income -= add_for_members(
            benunit, period, list(TAXED_BUT_NOT_COUNTED_BENEFITS), members
        )
        # IS Regs 1987 Sch 9 para 16(h): £10 a week of widowed parent's
        # allowance is disregarded; social_security_income counts it in full.
        # Not modelled: paras 36 and 37, which limit this and the war
        # pension disregards together.
        wpa_disregard = (
            IS.means_test.widowed_parents_allowance_disregard * WEEKS_IN_YEAR
        )
        income -= benunit.sum(
            min_(person("widowed_parents_allowance", period), wpa_disregard) * members
        )
        income += benunit("income_support_tariff_income", period)
        income -= tax
        # IS Regs 1987 reg 36(3)(b) and reg 38(1)(b)(ii), (3)(c) and (9)(b).
        income -= (
            add_for_members(benunit, period, ["pension_contributions"], members)
            * IS.means_test.pension_contribution_deduction_rate
        )
        # Schedule 8 disregards earnings only (regs 36(2) and 38(2)), so the
        # disregard is capped at the claimant's and partner's net earnings.
        # Statutory pay, pensions, benefits and maintenance are income other
        # than earnings (reg 40) and keep no part of it.
        return max_(0, income - benunit("income_support_earnings_disregard", period))
