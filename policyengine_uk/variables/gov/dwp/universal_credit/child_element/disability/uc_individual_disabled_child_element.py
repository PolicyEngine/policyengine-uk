from policyengine_uk.model_api import *


class uc_individual_disabled_child_element(Variable):
    value_type = float
    entity = Person
    label = "Universal Credit disabled child element"
    definition_period = YEAR
    unit = GBP
    documentation = (
        "The lower addition uses recorded DLA or PIP entitlement, including "
        "equivalent Scottish benefits. The model uses positive payments as "
        "evidence where entitlement is unknown. The existing model accepts "
        "the disability flag independently of payment evidence. The higher "
        "disabled child condition takes precedence."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/24/2",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/25/2",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.dwp.universal_credit.elements.child.disabled
        child = person(
            "is_child_or_qualifying_young_person_for_universal_credit", period
        ) & ~person("is_uc_claimant", period)
        higher_condition = person("meets_uc_higher_disabled_child_condition", period)
        dla_care = person("dla_sc_category", period)
        dla_mobility = person("dla_m_category", period)
        pip_daily_living = person("pip_dl_category", period)
        pip_mobility = person("pip_m_category", period)
        dla_award = (
            (dla_care != dla_care.possible_values.NONE)
            | (dla_mobility != dla_mobility.possible_values.NONE)
            | (person("dla", period) > 0)
        )
        pip_award = (person("age", period) >= p.pip_minimum_age) & (
            (pip_daily_living != pip_daily_living.possible_values.NONE)
            | (pip_mobility != pip_mobility.possible_values.NONE)
            | (person("pip", period) > 0)
        )
        qualifying_award = (dla_award | pip_award) & ~person(
            "uc_disabled_child_has_no_qualifying_award", period
        )
        disabled = qualifying_award | person("is_disabled_for_benefits", period)
        return (child & disabled & ~higher_condition) * p.amount * MONTHS_IN_YEAR
