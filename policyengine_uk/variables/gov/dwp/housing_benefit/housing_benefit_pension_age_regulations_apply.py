from policyengine_uk.model_api import *


class housing_benefit_pension_age_regulations_apply(Variable):
    value_type = bool
    entity = BenUnit
    label = "Housing Benefit falls under the pension-age regulations"
    documentation = (
        "The model uses the pension-age Housing Benefit regulations when the "
        "claimant or partner has reached the State Pension Credit qualifying age "
        "and neither is on Universal Credit, Income Support, income-based "
        "Jobseeker's Allowance or income-related Employment and Support "
        "Allowance. It reads Universal Credit entitlement before the benefit cap "
        "and deductions, including a pension-age tax-credit migrant's award. "
        "The other benefits use the shared Council Tax Reduction receipt flag, "
        "which excludes the benefit unit's awards when the household head "
        "applies for Council Tax Reduction alone."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/5",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/5",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/5",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/5",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/60A",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/61A",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        claimant_or_partner = person("is_claimant_or_partner", period)
        # HB (SPC) Regs 2006 reg 5(1): "has attained the qualifying age for
        # state pension credit"; reg 5(2) excludes the benefits below.
        over_qualifying_age = person(
            "has_attained_state_pension_credit_qualifying_age", period
        )
        attained_qualifying_age = benunit.any(claimant_or_partner & over_qualifying_age)
        # Regulation 5(2) excludes entitlement at any age. Read it before
        # the benefit cap, which depends on the Housing Benefit regime.
        on_universal_credit = benunit("is_uc_entitled", period)
        # Reg 5 names the same three benefits as the CTR pensioner test.
        on_income_related_benefit = benunit(
            "council_tax_reduction_relevant_income_based_benefit", period
        )
        return (
            attained_qualifying_age & ~on_universal_credit & ~on_income_related_benefit
        )
