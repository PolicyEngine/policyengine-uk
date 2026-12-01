from policyengine_uk.model_api import *


class housing_benefit_disability_premium_earnings_condition(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Working-age Housing Benefit disability premium earnings condition"
    documentation = (
        "Whether this person satisfies the disability premium conditions for "
        "the additional earnings disregard for a working couple. Supply the "
        "assessed qualification for statutory receipts, award history or "
        "certification facts that the annual inputs do not identify."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/paragraph/12",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/paragraph/13",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/4/part/III",
    )

    def formula(person, period, parameters):
        sda = "sda" if period.start.year >= 2015 else "sda_reported"
        qualifying_payment = (
            add(
                person,
                period,
                [
                    sda,
                    "attendance_allowance",
                    "dla_sc",
                    "dla_m",
                    "pip_dl",
                    "pip_m",
                    "armed_forces_independence_payment",
                ],
            )
            > 0
        )
        return ~person("has_attained_state_pension_credit_qualifying_age", period) & (
            qualifying_payment | person("is_blind", period)
        )
