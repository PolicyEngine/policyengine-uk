from policyengine_uk.model_api import *


class war_disablement_pension_certified_disablement_percent(Variable):
    value_type = float
    entity = Person
    label = "Certified War Disablement Pension disablement percentage"
    documentation = "The supplied composite disablement percentage certified under article 42 of the Service Pensions Order, or -1 when unknown. Article 6 basic pension bands start at 20 percent, and article 42(5) requires certified assessments at or above that level to be multiples of ten. This input does not assess injuries or infer a percentage from other disability benefits."
    definition_period = YEAR
    quantity_type = STOCK
    is_period_size_independent = True
    default_value = -1.0
    reference = "https://www.legislation.gov.uk/uksi/2006/606/article/42"
