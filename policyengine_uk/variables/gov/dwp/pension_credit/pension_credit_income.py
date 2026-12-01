from policyengine_uk.model_api import *
from policyengine_uk.utils.pension_credit import gross_pension_credit_earnings


class pension_credit_income(Variable):
    label = "Income for Pension Credit"
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2002/16/section/5",
        "https://www.legislation.gov.uk/ukpga/2002/16/section/15",
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/17",
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/17A",
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/17B",
    )
    documentation = (
        "Income and deductions of the claimant and partner, together with "
        "benefit-unit income sources. Dependants' income and deductions "
        "are excluded."
    )

    def formula(benunit, period, parameters):
        pc = parameters(period).gov.dwp.pension_credit
        sources = pc.guarantee_credit.income
        person = benunit.members
        is_claimant_or_partner = person("is_claimant_or_partner", period)
        total = 0
        for source in sources:
            if person.entity.get_variable(source).entity.is_person:
                # Nothing in the State Pension Credit Act 2002 ss. 15 to 16
                # or SPC Regs 2002 regs. 15 to 18 lets a loss on one source
                # be set against another, so a negative source, such as a
                # property loss, counts as nil.
                total += benunit.sum(
                    max_(0, person(source, period)) * is_claimant_or_partner
                )
            else:
                total += add(benunit, period, [source])

        # Benefit-unit sources (pension_credit_earnings, which already counts
        # only the claimant and partner, working tax credit and tariff income)
        # are counted once.
        bi = parameters(period).gov.contrib.ubi_center.basic_income
        if bi.interactions.include_in_means_tests:
            total += benunit.sum(
                person("basic_income", period) * is_claimant_or_partner
            )
        # Reg 17(10)(a) disregards tax only on income taken into account, and
        # Schedule IV paragraph 18 disregards actual income from capital. The
        # tax on earnings is the extra tax the earnings cause, so the income
        # tax deducted leaves out the tax on uncounted income, and the Step 7
        # charges, that the claimant and partner would pay without earnings
        # (legacy_means_test_deducted_income_tax, which the other legacy
        # means tests deduct too). Self-employed earnings are net of the
        # notional tax and contributions of the Computation of Earnings
        # Regulations 1996 reg. 14, in place of those actually payable on the
        # profit (reg. 17(11)).
        # The deduction can be negative for one person, where another
        # member's earnings move a Step 7 charge off them. The test takes the
        # counted members' sum less the tax actually payable on self-employed
        # profit, which the notional tax replaces, and floors that at nil, so
        # it never adds tax to income.
        income_tax = max_(
            0,
            benunit.sum(
                person("legacy_means_test_deducted_income_tax", period)
                * is_claimant_or_partner
            )
            - benunit("pension_credit_self_employment_income_tax", period),
        )
        tax = income_tax + benunit.sum(
            (
                add(
                    person,
                    period,
                    [
                        "national_insurance",
                        "pension_credit_self_employment_deductions",
                    ],
                )
                - add(person, period, ["ni_class_2", "ni_class_4"])
            )
            * is_claimant_or_partner
        )
        # Regulations 17A and 17B deduct qualifying contributions from earnings.
        payroll_deductions = add(
            person,
            period,
            ["ni_class_1_employee", "pension_credit_self_employment_deductions"],
        )
        earnings_after_payroll_deductions = max_(
            0,
            gross_pension_credit_earnings(person, period, pc.guarantee_credit)
            - payroll_deductions,
        )
        contributions = (
            max_(0, person("pension_contributions", period))
            * pc.income.pension_contributions_deduction
        )
        own_deduction = min_(earnings_after_payroll_deductions, contributions)
        net_earnings = max_(
            0,
            benunit.sum(earnings_after_payroll_deductions * is_claimant_or_partner)
            - benunit("pension_credit_employment_income_tax", period),
        )
        contribution_deduction = min_(
            net_earnings, benunit.sum(own_deduction * is_claimant_or_partner)
        )
        # Schedule VI earnings disregards (reg. 17(9)).
        earnings_disregard = benunit("pension_credit_earnings_disregard", period)
        return max_(0, total - tax - contribution_deduction - earnings_disregard)
