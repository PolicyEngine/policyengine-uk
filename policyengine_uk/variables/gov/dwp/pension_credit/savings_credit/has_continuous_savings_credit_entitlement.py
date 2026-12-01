from policyengine_uk.model_api import *


class has_continuous_savings_credit_entitlement(Variable):
    value_type = bool
    entity = Person
    label = "Has continuous Savings Credit entitlement since April 2016"
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2002/1792/regulation/7A"
    documentation = (
        "Set this for a member of the couple who had a Savings Credit award "
        "with effect from before 6 April 2016, was entitled immediately before "
        "that date, and has remained entitled continuously since then. "
        "The default assumes no such award history."
    )
