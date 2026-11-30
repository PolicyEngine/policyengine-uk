from policyengine_uk.model_api import *


class housing_benefit_pension_age_disability_earnings_condition(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Pension-age Housing Benefit disability earnings condition"
    documentation = (
        "Whether the person meets Schedule 4 paragraph 5(1) of the pension-age "
        "regulations, including the named disability payments, qualifying "
        "Working Tax Credit or a severe sight impairment certification. "
        "Supply this variable for a qualifying incapacity history, ESA phase "
        "or other statutory fact absent from the annual inputs."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/4/paragraph/5",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/5/paragraph/5",
    )

    def formula(person, period, parameters):
        receipt = (
            add(
                person,
                period,
                [
                    "sda",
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
        esa_group = person("housing_benefit_esa_earnings_disregard_group", period)
        active_wtc = person.benunit("working_tax_credit", period) > 0
        disabled_wtc = (
            (person.benunit("WTC_disabled_element", period) > 0)
            & person("is_disabled_for_benefits", period)
            & (person("weekly_hours", period) >= 16)
        )
        severe_wtc = (
            person.benunit("WTC_severely_disabled_element", period) > 0
        ) & person("is_severely_disabled_for_benefits", period)
        return (
            receipt
            | person("is_blind", period)
            | esa_group
            | (active_wtc & (disabled_wtc | severe_wtc))
        )
