from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.num_disabled_claimants_or_partners_for_legacy_benefits import (
    meets_wtc_disability_condition,
)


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
            & meets_wtc_disability_condition(person, period)
            & person("is_claimant_or_partner", period)
        )
        return benunit.sum(person_qualifies) * WTC.elements.disabled
