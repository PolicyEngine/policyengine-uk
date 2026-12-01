from policyengine_uk.model_api import *
from policyengine_uk.utils.carer_support_payment_award_weeks import dated_overlaps


class carer_support_payment_overlapping_benefits(Variable):
    value_type = float
    entity = Person
    label = "Benefits that overlap with Carer Support Payment"
    documentation = (
        "Overlapping benefits by which regulation 16(2) of the Carer's "
        "Assistance (Carer Support Payment) (Scotland) Regulations 2023 "
        "reduces Carer Support Payment. The formula sums award-week amounts "
        "where supplied and uses qualifying annual receipts otherwise."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2023/302/regulation/16"

    def formula(person, period, parameters):
        csp = parameters(period).gov.social_security_scotland.carer_support_payment
        annual_overlap = add(person, period, csp.overlapping_benefits)
        overlaps = dated_overlaps(person, period)
        if not overlaps:
            return annual_overlap
        amounts = list(overlaps.values())
        dated = np.any([amount >= 0 for amount in amounts], axis=0)
        return where(dated, np.sum(max_(amounts, 0), axis=0), annual_overlap)
