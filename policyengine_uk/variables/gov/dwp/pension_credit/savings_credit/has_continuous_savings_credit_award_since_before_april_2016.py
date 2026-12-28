from policyengine_uk.model_api import *


class has_continuous_savings_credit_award_since_before_april_2016(Variable):
    label = "Continuous Savings Credit entitlement since before 6 April 2016"
    entity = BenUnit
    definition_period = YEAR
    value_type = bool
    default_value = False
    reference = "https://www.legislation.gov.uk/uksi/2002/1792/regulation/7A"
    documentation = (
        "Set to true if either partner had a Savings Credit award effective "
        "before 6 April 2016, was entitled immediately before that date and "
        "has remained entitled ever since. Reported Pension Credit does not "
        "prove this history and the model does not infer it from that report. "
        "The default of false understates Savings Credit for otherwise eligible "
        "mixed-age couples with this protection."
    )
