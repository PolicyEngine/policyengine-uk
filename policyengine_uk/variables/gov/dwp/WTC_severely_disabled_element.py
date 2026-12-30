from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp._tax_credit_periods import worker_days
from policyengine_uk.variables.gov.dwp._tax_credit_rates import element_for_year


class WTC_severely_disabled_element(Variable):
    value_type = float
    entity = BenUnit
    label = "Working Tax Credit severely disabled element"
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2002/2005/regulation/17"
    unit = GBP

    def formula(benunit, period, parameters):
        WTC = parameters(period).gov.dwp.tax_credits.working_tax_credit
        person = benunit.members
        # The claimant, or either joint claimant, who is severely disabled
        # (reg 17); a severely disabled child counts for CTC instead.
        severely_disabled_claimants = benunit.sum(
            person("is_claimant_or_partner", period)
            & person("is_severely_disabled_for_benefits", period)
        )
        amount = severely_disabled_claimants * element_for_year(
            WTC.elements.severely_disabled,
            period,
            worker_days(benunit, period, parameters),
        )
        return benunit("is_WTC_eligible", period) * amount
