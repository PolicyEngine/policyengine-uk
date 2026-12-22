from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.variables.firm.support.desnz.firm_ggss_tariff_guarantee_cohort import (
    GGSSTariffCohort,
)

KWH_PER_MWH = 1_000

# Tariff parameter folder under gov.desnz.green_gas_support_scheme.tariff for
# each cohort with published tariffs.
COHORT_TARIFFS = {
    GGSSTariffCohort.OCTOBER_2023_TO_SEPTEMBER_2024: "cohort_2023_10",
    GGSSTariffCohort.FROM_OCTOBER_2024: "cohort_2024_10",
}


class firm_green_gas_support_scheme_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Green Gas Support Scheme payments received by the firm"
    documentation = (
        "Green Gas Support Scheme tariff payments for biomethane injected "
        "into the gas grid. Ofgem pays them from the Green Gas Levy on gas "
        "suppliers, so they are levy-funded support, not Exchequer money. "
        "Formula: biomethane injected (firm_ggss_biomethane_injected_mwh, "
        "floored at 0) split into three tiers by "
        "gov.desnz.green_gas_support_scheme.tier_limit (up to 60,000 MWh, "
        "the next 40,000 MWh, and the next 150,000 MWh; nothing above "
        "250,000 MWh), each tier times its tariff per kWh for the firm's "
        "tariff guarantee cohort (firm_ggss_tariff_guarantee_cohort), times "
        "1,000 kWh per MWh. Tariffs are read at 30 April. The October 2024 "
        "cohort reads its 2025-26 tariffs from 2025-26; the October 2023 "
        "cohort reads its base tariffs (from 1 October 2023) from 2024-25. "
        "Later CPI-uprated tariffs are only in Ofgem files, so the last "
        "published tariffs are carried forward, not a forecast. Payments end "
        "by 31 March 2043, so the rule gives 0 from 2043-44. Cohorts before "
        "October 2023 give 0: their tariffs are not in the law check, so not "
        "modelled, not a finding that nothing was paid. Not modelled: the "
        "15-year tariff lifetime of each plant (the input should hold only "
        "eligible injection) and degression. The payment is not netted off "
        "any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.gov.uk/government/publications/green-gas-support-scheme-ggss-annual-tariff-reviews-and-tariff-change-notices/green-gas-support-scheme-ggss-annual-tariff-review-2025",
        "https://www.gov.uk/government/publications/green-gas-support-scheme-ggss",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.desnz.green_gas_support_scheme
        mwh = max_(firm("firm_ggss_biomethane_injected_mwh", period), 0)
        cohort = firm("firm_ggss_tariff_guarantee_cohort", period)
        limits = p.tier_limit
        tier_mwh = [
            min_(mwh, limits.tier_1),
            clip(mwh - limits.tier_1, 0, limits.tier_2 - limits.tier_1),
            clip(mwh - limits.tier_2, 0, limits.tier_3 - limits.tier_2),
        ]
        payment = firm.filled_array(0.0)
        for cohort_value, folder in COHORT_TARIFFS.items():
            tariff = getattr(p.tariff, folder)
            rates = [tariff.tier_1, tariff.tier_2, tariff.tier_3]
            cohort_payment = sum(
                quantity * rate * KWH_PER_MWH
                for quantity, rate in zip(tier_mwh, rates)
            )
            payment = where(cohort == cohort_value, cohort_payment, payment)
        return payment
