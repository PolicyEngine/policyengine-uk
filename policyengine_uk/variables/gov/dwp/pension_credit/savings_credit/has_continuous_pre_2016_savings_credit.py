from policyengine_uk.model_api import *


class has_continuous_pre_2016_savings_credit(Variable):
    value_type = bool
    entity = BenUnit
    label = "Has continuous Savings Credit entitlement since before April 2016"
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2002/1792/regulation/7A"
    documentation = (
        "One member received a Savings Credit award effective before 6 April 2016 "
        "and remained entitled from immediately before that date onwards. Supply "
        "this award history for a couple spanning the Savings Credit cutoff. "
        "A Pension Credit or Housing Benefit saving from May 2019 does not "
        "establish continuous entitlement to Savings Credit."
    )
