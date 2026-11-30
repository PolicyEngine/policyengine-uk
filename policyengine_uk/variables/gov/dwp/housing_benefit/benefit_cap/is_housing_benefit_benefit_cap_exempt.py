from policyengine_uk.model_api import *


class is_housing_benefit_benefit_cap_exempt(Variable):
    value_type = bool
    entity = BenUnit
    label = "Exempt from the Housing Benefit benefit cap"
    documentation = (
        "Whether the model exempts the family from the Housing Benefit cap. "
        "It checks the Working Tax Credit and specified-benefit exemptions "
        "and whether the pension-age Housing Benefit regulations apply. The "
        "earnings threshold and the limited capability for work and "
        "work-related activity and carer elements belong to the Universal "
        "Credit cap rules."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/75A",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/75E",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/75F",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/5",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/73A",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/73E",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/73F",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/5",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/82",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/83",
    )

    def formula(benunit, period, parameters):
        return (
            benunit("is_housing_benefit_benefit_cap_exempt_working_tax_credit", period)
            | benunit("is_housing_benefit_benefit_cap_exempt_specified_benefit", period)
            | benunit("housing_benefit_pension_age_regulations_apply", period)
        )
