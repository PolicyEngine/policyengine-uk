from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.legacy_benefits_closed import (
    family_reports_working_tax_credit,
)


class would_claim_WTC(Variable):
    value_type = bool
    entity = BenUnit
    label = "Would claim Working Tax Credit"
    documentation = "Whether this family would claim Working Tax Credit if eligible"
    definition_period = YEAR

    def formula(benunit, period, parameters):
        reported_wtc = family_reports_working_tax_credit(benunit, period)
        claims_all_entitled_benefits = benunit("claims_all_entitled_benefits", period)
        return reported_wtc | claims_all_entitled_benefits
