from policyengine_uk.model_api import *


class war_disablement_pension_article6_route(Variable):
    value_type = float
    entity = Person
    label = "Certified Article 6 War Disablement Pension route"
    documentation = "The supplied assessment route: -1 means unknown, 0 means explicitly outside Article 6, and 1 confirms an Article 6 route under the Service Pensions Order. This is an adjudicated fact, not a model assessment of service causation, medical conditions, the end of service or entitlement to a final payment."
    definition_period = YEAR
    quantity_type = STOCK
    is_period_size_independent = True
    default_value = -1.0
    reference = "https://www.legislation.gov.uk/uksi/2006/606/article/6"
