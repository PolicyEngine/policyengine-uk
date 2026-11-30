from policyengine_uk.model_api import *


class is_housing_benefit_benefit_cap_exempt_working_tax_credit(Variable):
    value_type = bool
    entity = BenUnit
    label = "Exempt from the Housing Benefit benefit cap through Working Tax Credit"
    documentation = (
        "Whether a positive Working Tax Credit award exempts the family from "
        "the Housing Benefit cap in the model. The law uses the claimant's or "
        "couple's entitlement and also provides a 39-week exemption after "
        "qualifying recent work. The model checks the annual award."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/75E",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/73E",
    )

    def formula(benunit, period, parameters):
        return benunit("working_tax_credit", period) > 0
