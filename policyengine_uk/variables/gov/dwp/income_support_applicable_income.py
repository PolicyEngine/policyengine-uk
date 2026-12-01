from policyengine_uk.model_api import *
from policyengine_uk.utils.legacy_means_test_tax import (
    income_support_class_2,
    legacy_notional_class_4,
)


class income_support_applicable_income(Variable):
    value_type = float
    entity = BenUnit
    label = "Relevant income for Income Support means test"
    documentation = (
        "The claimant's and partner's income for Income Support, including "
        "statutory sick, maternity and paternity pay, spousal maintenance and "
        "tariff income from capital, less the income tax on that income, "
        "Class 1, Class 2 where payable, notional Class 4 on trade profit, "
        "half of pension contributions up to the member’s net earnings or qualifying statutory pay, "
        "£10 a week of "
        "widowed parent's allowance and the Schedule 8 earnings disregard, "
        "which is capped at net earnings (income_support_earnings_disregard). "
        "A trading loss leaves earnings in another employment intact. "
        "Child maintenance is disregarded. Income derived from capital, such "
        "as rent from property, interest and dividends, is treated as capital "
        "from the date it is due (regulation 48(4)) and disregarded as income "
        "(Schedule 9 paragraph 22); the capital counts through the capital "
        "limit and tariff income. Tax on that income is not deducted, as "
        "Schedule 9 paragraph 1 disregards tax only on income taken into "
        "account. Rent for letting part of the home stays income, less the "
        "paragraph 19 disregard. Rent from other premises whose value is "
        "disregarded (Schedule 10 paragraphs 2, 4 and 25 to 28) also stays "
        "income, but the model cannot identify those premises."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/8",
        "https://www.legislation.gov.uk/uksi/1987/1967/regulation/36",
        "https://www.legislation.gov.uk/uksi/1987/1967/regulation/38",
        "https://www.legislation.gov.uk/uksi/1987/1967/regulation/39",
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
            "private_pension_income",
            "legacy_benefits_home_letting_income",
            # Employer statutory pay is other income (regs 35(2)(b), 40(1)).
            "statutory_sick_pay",
            "statutory_maternity_pay",
            "statutory_paternity_pay",
            # Reg 40 and Sch 9 para 15(3)(a): spousal maintenance is
            # non-earnings income, even when paid voluntarily. Child
            # maintenance (maintenance_income) is disregarded by para 73.
            "spousal_maintenance_income",
        ]
        bi = parameters(period).gov.contrib.ubi_center.basic_income
        if bi.interactions.include_in_means_tests:
            INCOME_COMPONENTS.append("basic_income")
        income = add_for_members(benunit, period, INCOME_COMPONENTS, members)
        # Regulation 38(11) keeps a loss in one employment from reducing
        # earnings from another employment.
        trade_profit = max_(0, person("self_employment_income", period))
        income += benunit.sum(trade_profit * members)
        # Remove actual Class 4 from the aggregate, then add the notional
        # deduction on the trade profit for the Income Support assessment.
        earnings_ni = (
            max_(
                0,
                person("national_insurance", period)
                - person("ni_class_3", period)
                - person("ni_class_4", period)
                - person("ni_class_2", period),
            )
            + income_support_class_2(person, period, parameters)
            + legacy_notional_class_4(
                person,
                period,
                parameters,
                person.benunit("income_support_claim_date", period),
            )
        )
        # A member may have a negative tax deduction when another member
        # moves a Step 7 charge off them. Floor the counted members' tax at nil.
        member_tax = person("legacy_means_test_deducted_income_tax", period)
        tax = max_(0, benunit.sum(member_tax * members)) + benunit.sum(
            earnings_ni * members
        )
        income += add_for_members(benunit, period, ["social_security_income"], members)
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
        # Regs 36 and 38 allow pension payments against earnings. Schedule 9
        # paragraph 4 also allows them against the specified statutory pay.
        pay = add(
            person,
            period,
            [
                "employment_income",
                "statutory_sick_pay",
                "statutory_maternity_pay",
                "statutory_paternity_pay",
            ],
        )
        qualifying_income = max_(0, pay) + trade_profit
        # Allocate the modelled income tax between earnings, statutory pay
        # and the other income it taxes. Cap the pension deduction per member.
        taxable_income = max_(qualifying_income, person("total_income", period))
        share = qualifying_income / where(taxable_income > 0, taxable_income, 1)
        qualifying_net_income = max_(
            0, qualifying_income - max_(0, member_tax) * share - earnings_ni
        )
        pension_deduction = min_(
            qualifying_net_income,
            person("pension_contributions", period)
            * IS.means_test.pension_contribution_deduction_rate,
        )
        income -= benunit.sum(pension_deduction * members)
        # Schedule 8 disregards earnings only (regs 36(2) and 38(2)), so the
        # disregard is capped at the claimant's and partner's net earnings.
        # Statutory pay, pensions, benefits and maintenance are income other
        # than earnings (reg 40) and keep no part of it.
        return max_(0, income - benunit("income_support_earnings_disregard", period))
