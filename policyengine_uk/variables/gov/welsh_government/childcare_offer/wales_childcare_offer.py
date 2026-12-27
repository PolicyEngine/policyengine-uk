from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_award_periods import averaged_over_the_year


class wales_childcare_offer(Variable):
    value_type = float
    entity = BenUnit
    label = "Childcare Offer for Wales"
    documentation = (
        "The annual value of the childcare element of the Childcare Offer for "
        "Wales for the family's children. See wales_childcare_offer_per_child."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "wales_childcare_offer_eligible"

    def formula(benunit, period, parameters):
        value = add(benunit, period, ["wales_childcare_offer_per_child"])
        # An award with limited capability for work can open the offer.
        return averaged_over_the_year(
            benunit,
            period,
            parameters,
            "wales_childcare_offer",
            value,
            concerns=lambda: value > 0,
        )
