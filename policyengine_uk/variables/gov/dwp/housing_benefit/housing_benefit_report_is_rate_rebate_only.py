from policyengine_uk.model_api import *


class housing_benefit_report_is_rate_rebate_only(Variable):
    value_type = bool
    entity = Person
    label = "Housing Benefit report covers only a Northern Ireland rate rebate"
    documentation = (
        "Set this input to true when the person's Housing Benefit report "
        "consists solely of a Northern Ireland rate rebate. Regulations 12 "
        "and 13 distinguish rebates on rates from rebates or allowances on "
        "rent and similar payments, including qualifying mooring or site "
        "payments. A Universal Credit claim can end the rate rebate the day "
        "before Universal Credit entitlement starts or would start. Rent "
        "support normally runs on for two weeks. The model reads this input "
        "for the first-day Universal Credit education check in Northern "
        "Ireland. The flag defaults to false and also takes false for a "
        "report that includes both forms."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/12",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/13",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/12",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/13",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/6",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/29",
    )
