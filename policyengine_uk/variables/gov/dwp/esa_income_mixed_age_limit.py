from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.esa_income_eligible import (
    without_income_related_esa,
)


class esa_income_mixed_age_limit(Variable):
    value_type = float
    entity = BenUnit
    label = "Income-related ESA limit for a mixed-age couple"
    documentation = (
        "The annual shortfall between the couple's ESA applicable amount and "
        "their income, before the Pension Credit bar and any part-year payment. "
        "The model uses Income Support income with ESA tariff income, counts "
        "miscellaneous receipts as other income and disregards the claimant's "
        "permitted earnings. It omits housing costs and special cases."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2007/5/section/4",
        "https://www.legislation.gov.uk/ukpga/2007/5/schedule/1/paragraph/6",
        "https://www.legislation.gov.uk/uksi/2008/794/regulation/67",
        "https://www.legislation.gov.uk/uksi/2008/794/schedule/4",
        "https://www.legislation.gov.uk/uksi/2008/794/regulation/83",
        "https://www.legislation.gov.uk/uksi/2008/794/regulation/104",
        "https://www.legislation.gov.uk/uksi/2008/794/regulation/105",
        "https://www.legislation.gov.uk/uksi/2008/794/regulation/118",
        "https://www.legislation.gov.uk/uksi/2008/794/schedule/7/paragraph/5",
    )

    def formula(benunit, period, parameters):
        esa = parameters(period).gov.dwp.ESA.income
        # Schedule 4 paras 3, 5 and 11 to 13. Each component reduces the
        # pensioner premium pound for pound. The enhanced disability premium
        # cannot accompany it.
        basic = (esa.couple + esa.couple_pensioner_premium) * WEEKS_IN_YEAR
        # The severe disability premium reads a carer's Universal Credit,
        # which can depend on the ESA award through work capability.
        with without_income_related_esa(benunit, period, "esa_income_limit") as family:
            premiums = add(
                family, period, ["severe_disability_premium", "carer_premium"]
            )
            person = family.members
            couple = person("is_claimant_or_partner", period)
            pensioner = person("is_SP_age", period)
            mixed = family.any(couple & pensioner) & family.any(couple & ~pensioner)
            # Regulations 83, 104 and 105. Income Support omits other
            # receipts such as an annuity reported as miscellaneous income.
            income = family("income_support_applicable_income", period)
            other = family.sum(max_(0, person("miscellaneous_income", period)) * couple)
            # Replace the Income Support tariff with the ESA tariff (reg 118).
            tariff = family("esa_income_tariff_income", period)
            income = income - family("income_support_tariff_income", period) + tariff
            # Schedule 7 para 5. The younger claimant has passed the exempt
            # work test. Deduct only earnings still counted by Income Support.
            permitted = (
                family.sum(
                    person("esa_exempt_work_earnings", period) * couple * ~pensioner
                )
                * WEEKS_IN_YEAR
            )
            counted = family("income_support_net_earnings", period) - family(
                "income_support_earnings_disregard", period
            )
            income = max_(0, income + other - min_(permitted, counted))
            return where(mixed, max_(0, basic + premiums - income), 0)
