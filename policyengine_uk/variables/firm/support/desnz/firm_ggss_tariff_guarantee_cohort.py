from policyengine_uk.model_api import *


class GGSSTariffCohort(Enum):
    NONE = "No Green Gas Support Scheme tariff"
    BEFORE_OCTOBER_2023 = "Tariff guarantee applied for before 1 October 2023"
    OCTOBER_2023_TO_SEPTEMBER_2024 = (
        "Tariff guarantee applied for from 1 October 2023 to 30 September 2024"
    )
    FROM_OCTOBER_2024 = "Tariff guarantee applied for from 1 October 2024"


class firm_ggss_tariff_guarantee_cohort(Variable):
    value_type = Enum
    entity = Firm
    label = "Green Gas Support Scheme tariff guarantee cohort"
    documentation = (
        "When the firm applied for its Green Gas Support Scheme tariff "
        "guarantee, which sets its tariffs. Read by "
        "firm_green_gas_support_scheme_receipt. Defaults to NONE."
    )
    definition_period = YEAR
    hidden_input = True
    possible_values = GGSSTariffCohort
    default_value = GGSSTariffCohort.NONE
    reference = "https://www.gov.uk/government/publications/green-gas-support-scheme-ggss-annual-tariff-reviews-and-tariff-change-notices"
