from policyengine_uk.model_api import *


class war_disablement_pension_basic_yearly_rate(Variable):
    value_type = float
    entity = Person
    label = "War Disablement Pension scheduled basic yearly rate"
    documentation = (
        "The native yearly amount in Schedule 1 Part II of the Service "
        "Pensions Order, before supplements, compensation adjustments or "
        "other reductions. This is a YEAR/STOCK rate snapshot for fiscal "
        "2026, not an annual receipt or final payable award. An unavailable "
        "calculation has a zero placeholder; read the availability and "
        "support status alongside it."
    )
    definition_period = YEAR
    quantity_type = STOCK
    is_period_size_independent = True
    unit = GBP
    defined_for = "war_disablement_pension_basic_yearly_rate_available"
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/606/article/6",
        "https://www.legislation.gov.uk/uksi/2026/101/schedule/1/made",
    )

    def formula(person, period, parameters):
        assessment = person(
            "war_disablement_pension_certified_disablement_percent", period
        )
        p = parameters(period).gov.mod.war_pension_scheme.basic
        return p.yearly_rate.calc(assessment)
