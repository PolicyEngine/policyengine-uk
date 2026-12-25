from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.hmrc.tax_free_childcare._top_up import (
    tax_free_childcare_declaration_periods,
)


class tax_free_childcare_eligible_declaration_periods(Variable):
    value_type = int
    entity = BenUnit
    label = "Tax-Free Childcare eligible declaration periods"
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2015/448/regulation/9"

    def formula(benunit, period, parameters):
        eligible = benunit("tax_free_childcare_eligible", period)
        return eligible * tax_free_childcare_declaration_periods(
            benunit, period, parameters
        )
