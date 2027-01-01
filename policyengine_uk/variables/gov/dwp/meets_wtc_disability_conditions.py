from policyengine_uk.model_api import *


class meets_wtc_disability_conditions(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Working Tax Credit disability conditions before hours"
    documentation = (
        "Regulation 9(1)(b) and (c). The generic disability flag remains "
        "a proxy for a qualifying case. From 2015, a positive annual Case C "
        "award also counts. Both routes require the Schedule 1 condition."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2002/2005/regulation/9"

    def formula(person, period, parameters):
        return person("is_disabled_for_benefits", period)

    def formula_2015(person, period, parameters):
        qualifying_case = (
            person("is_disabled_for_benefits", period)
            | (person("pip", period) > 0)
            | (person("dla", period) > 0)
            | (person("attendance_allowance_for_annual_tests", period) > 0)
            | (person("armed_forces_independence_payment", period) > 0)
        )
        wtc = parameters(period).gov.dwp.tax_credits.working_tax_credit
        if wtc.scottish_disability_worker:
            qualifying_case = (
                qualifying_case
                | (person("adult_disability_payment", period) > 0)
                | (person("child_disability_payment", period) > 0)
            )
        return qualifying_case & person("meets_wtc_schedule_1", period)
