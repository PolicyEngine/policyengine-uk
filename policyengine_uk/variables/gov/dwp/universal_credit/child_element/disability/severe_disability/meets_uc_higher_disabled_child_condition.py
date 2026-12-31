from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_disabled_child import award_shares


class meets_uc_higher_disabled_child_condition(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Universal Credit higher disabled child condition"
    definition_period = YEAR
    documentation = (
        "The higher UC disabled child condition has an independent certified "
        "blindness limb and qualifying DLA care or PIP daily living awards. "
        "For a known award category the amount divided by 52 weeks at that "
        "rate estimates the share of the year covered, capped at one. "
        "The largest annual addition wins. Without a category the model "
        "retains the full-year paid-amount proxies and their tolerances. "
        "Highest-rate CDP care and enhanced ADP daily living awards also "
        "qualify. The model reads paid awards. The child amount separately checks "
        "dependent child or qualifying young person status and excludes "
        "the UC claimant. The shared tax-credit severe disability flag, "
        "attendance allowance and AFIP do not establish this UC condition."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/24",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/25",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.dwp.universal_credit.elements.child
        lower, higher = award_shares(person, period, parameters)
        # A full higher entitlement still excludes the lower tier if a
        # reform sets the higher amount to zero.
        return (higher == 1) | (
            (higher > 0)
            & (higher * p.severely_disabled.amount >= lower * p.disabled.amount)
        )
