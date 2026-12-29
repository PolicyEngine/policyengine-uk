from policyengine_uk.model_api import *


class uk_total_employment_income(Variable):
    label = "UK total of employment income"
    documentation = (
        "employment_income summed over all UK people at their households' "
        "weights, the same on every household. Whoever holds the whole "
        "population supplies it (policyengine_uk.utils.uk_totals.add_uk_totals), "
        "so that a simulation of part of the UK gives each household its "
        "share of UK employment income in the labour part of "
        "firm_tax_incidence. It holds baseline employment income: a reform "
        "that changes employment income does not change it. 0 where not "
        "supplied."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP
    quantity_type = FLOW
    uprating = "gov.economic_assumptions.indices.uk_totals.average_earnings"
