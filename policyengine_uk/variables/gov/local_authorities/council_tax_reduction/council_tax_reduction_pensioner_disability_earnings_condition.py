from policyengine_uk.model_api import *


class council_tax_reduction_pensioner_disability_earnings_condition(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Pensioner Council Tax Reduction disability earnings condition"
    documentation = (
        "Whether this person satisfies paragraph 5(1) of the pensioner "
        "earnings schedule in England, Wales or Scotland. The calculation "
        "reads the named disability payments available as model inputs, "
        "severe sight impairment and qualifying Working Tax Credit. Supply "
        "the assessed condition for scheme-specific payments, qualifying "
        "incapacity history or ESA phase where the model lacks those facts."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/4/paragraph/5",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/3/paragraph/5",
        "https://www.legislation.gov.uk/ssi/2012/319/schedule/2/paragraph/5",
    )

    def formula(person, period, parameters):
        sda = "sda" if period.start.year >= 2015 else "sda_reported"
        payments = [
            sda,
            "attendance_allowance",
            "dla_sc",
            "dla_m",
            "pip_dl",
            "pip_m",
            "armed_forces_independence_payment",
        ]
        qualifies = (add(person, period, payments) > 0) | person("is_blind", period)
        if not parameters(period).gov.dwp.tax_credits.active:
            return qualifies

        benunit = person.benunit
        disabled_wtc = (
            (benunit("WTC_disabled_element", period) > 0)
            & person("is_disabled_for_benefits", period)
            & (person("weekly_hours", period) >= 16)
        )
        severe_wtc = (benunit("WTC_severely_disabled_element", period) > 0) & person(
            "is_severely_disabled_for_benefits", period
        )
        return qualifies | (
            (benunit("working_tax_credit", period) > 0) & (disabled_wtc | severe_wtc)
        )
