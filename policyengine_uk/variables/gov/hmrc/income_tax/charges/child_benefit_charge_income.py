from policyengine_uk.model_api import *


class child_benefit_charge_income(Variable):
    value_type = float
    entity = Person
    label = "Income the High Income Child Benefit Charge is based on"
    documentation = (
        "The person's own adjusted net income (ITEPA 2003 s. 681B). Under the "
        "household income reform, the whole benefit unit's. The charge and the "
        "opt-out from payment both read this for the person who would be "
        "charged, so they always go by the same income."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2003/1/section/681B"

    def formula(person, period, parameters):
        income = person("adjusted_net_income", period)
        if parameters(period).gov.contrib.conservatives.cb_hitc_household:
            return person.benunit.sum(income)
        return income
