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
        "rate estimates the share of the year covered, in whole months, at "
        "least one and at most twelve. Where a lower category has more than a "
        "full year's amount, and enough to show the top rate, the model takes "
        "the rate to have fallen during the year, and the amount splits the "
        "months between the two. Arrears can give the same amount. "
        "An entered highest care or enhanced daily living category counts "
        "for a full year if its weekly rate is zero. Without a category "
        "the full-year proxy requires a positive amount meeting the "
        "threshold after tolerance. "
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
        _, higher = award_shares(person, period, parameters)
        return higher > 0
