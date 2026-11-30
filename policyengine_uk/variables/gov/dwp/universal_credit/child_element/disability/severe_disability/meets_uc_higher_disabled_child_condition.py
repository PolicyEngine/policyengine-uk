from policyengine_uk.model_api import *


class meets_uc_higher_disabled_child_condition(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Universal Credit higher disabled child condition"
    definition_period = YEAR
    documentation = (
        "The higher UC disabled child condition has an independent certified "
        "blindness limb and qualifying DLA care or PIP daily living awards. "
        "For a positive DLA care or PIP daily living payment, the recorded "
        "award category determines the rate. When the category is missing, "
        "the model estimates the rate using the payment and a weekly "
        "tolerance. Equivalent Scottish awards can use the DLA and PIP "
        "fields. The model has no separate input for entitlement during a "
        "hospital stay. The child amount separately checks "
        "dependent child or qualifying young person status and excludes "
        "the UC claimant. The shared tax-credit severe disability flag, "
        "attendance allowance and AFIP do not establish this UC condition."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/24",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/25",
    )

    def formula(person, period, parameters):
        dwp = parameters(period).gov.dwp
        tolerance = (
            dwp.universal_credit.elements.child.severely_disabled.benefit_amount_tolerance
            * WEEKS_IN_YEAR
        )
        dla_care_category = person("dla_sc_category", period)
        dla_care = person("dla_sc", period)
        highest_dla_care = (dla_care > 0) & (
            (dla_care_category == dla_care_category.possible_values.HIGHER)
            | (
                (dla_care_category == dla_care_category.possible_values.NONE)
                & (dla_care >= dwp.dla.self_care.higher * WEEKS_IN_YEAR - tolerance)
            )
        )
        pip_daily_living_category = person("pip_dl_category", period)
        pip_daily_living = person("pip_dl", period)
        enhanced_pip_daily_living = (pip_daily_living > 0) & (
            (
                pip_daily_living_category
                == pip_daily_living_category.possible_values.ENHANCED
            )
            | (
                (
                    pip_daily_living_category
                    == pip_daily_living_category.possible_values.NONE
                )
                & (
                    pip_daily_living
                    >= dwp.pip.daily_living.enhanced * WEEKS_IN_YEAR - tolerance
                )
            )
        )
        return person("is_blind", period) | highest_dla_care | enhanced_pip_daily_living
