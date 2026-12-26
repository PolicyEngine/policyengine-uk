from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_award_periods import (
    QUARTERS_IN_YEAR,
    quarters_without_award,
)


class tax_free_childcare_eligible_declaration_periods(Variable):
    value_type = int
    entity = BenUnit
    label = "Tax-Free Childcare eligible declaration periods"
    definition_period = YEAR
    documentation = (
        "How many of the year's four entitlement periods of three months the "
        "family is eligible for. That is all of them, except in 2021-22 where "
        "Universal Credit is payable for some months: a family isn't eligible "
        "in a quarter with an assessment period with an award."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2015/448/regulation/9",
        "https://www.legislation.gov.uk/ukpga/2014/28/section/11",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.hmrc.tax_free_childcare
        eligible = benunit("tax_free_childcare_eligible", period)
        quarters = quarters_without_award(benunit, period, parameters)
        if quarters is None:
            return eligible * p.declaration_periods_per_year
        return eligible * quarters * p.declaration_periods_per_year // QUARTERS_IN_YEAR
