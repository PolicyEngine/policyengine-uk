from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp._tax_credit_periods import worker_days
from policyengine_uk.variables.gov.dwp._tax_credit_rates import element_for_year


class WTC_disabled_element(Variable):
    value_type = float
    entity = BenUnit
    label = "Working Tax Credit disabled element"
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2002/2005/part/1",
        "https://www.legislation.gov.uk/uksi/2002/2005/regulation/9",
    )
    unit = GBP
    defined_for = "is_WTC_eligible"

    def formula(benunit, period, parameters):
        WTC = parameters(period).gov.dwp.tax_credits.working_tax_credit
        person = benunit.members
        person_meets_hours = person("weekly_hours", period) >= WTC.min_hours.lower
        person_qualifies = (
            person_meets_hours
            & person("meets_wtc_disability_conditions", period)
            & person("is_claimant_or_partner", period)
        )
        # An element for each member of a couple who qualifies.
        return benunit.sum(person_qualifies) * element_for_year(
            WTC.elements.disabled, period, worker_days(benunit, period, parameters)
        )
