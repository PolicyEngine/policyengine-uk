from policyengine_uk.model_api import *
from policyengine_uk.utils.benefit_cap import benefit_cap_annual_limit


class housing_benefit_benefit_cap(Variable):
    value_type = float
    entity = BenUnit
    label = "Housing Benefit benefit cap"
    documentation = (
        "Annual benefits limit for the family's Housing Benefit cap. The "
        "model selects the single or other rate using family status and the "
        "Greater London or outside-London rate using the recorded region. It "
        "returns infinity for an exempt family. The regulations divide the "
        "annual limit by 52 and round to the nearest penny. The model applies "
        "the annual limit directly."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/75A",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/75CA",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/73A",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/73CA",
    )

    def formula(benunit, period, parameters):
        limit = benefit_cap_annual_limit(
            benunit,
            period,
            parameters,
            benunit("is_housing_benefit_benefit_cap_single_claimant_rate", period),
        )
        exempt = benunit("is_housing_benefit_benefit_cap_exempt", period)
        return where(exempt, np.inf, limit)
