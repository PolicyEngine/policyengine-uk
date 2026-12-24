from policyengine_uk.model_api import *


class support_for_mortgage_interest_insurance_payments(Variable):
    value_type = float
    entity = BenUnit
    label = "mortgage payment protection insurance received"
    documentation = (
        "What the family received in the year from insurance against being "
        "unable to pay the mortgage, for the payments on it and for the months "
        "when the loan is payable. Insurance cannot take a month's loan below "
        "nil, so count no more for any month than the loan for that month: for "
        "£1,000 received in one month when the loan is £305 a month, enter 305. "
        "It comes off the loan for a claimant of "
        "Universal Credit or one of the older benefits, not for Pension Credit. "
        "Nothing else in the model reads it."
    )
    definition_period = YEAR
    unit = GBP
    reference = ("https://www.legislation.gov.uk/uksi/2017/725/regulation/14A",)
