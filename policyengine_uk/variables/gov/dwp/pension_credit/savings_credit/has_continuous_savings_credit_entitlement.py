from policyengine_uk.model_api import *


class has_continuous_savings_credit_entitlement(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Has continuous Savings Credit entitlement from before 6 April 2016"
    documentation = (
        "Set this for a claimant or partner whose Savings Credit award took "
        "effect before 6 April 2016, who was entitled immediately before that "
        "date and who has remained entitled continuously since then. The "
        "default is false. This is the Savings Credit saving for couples who "
        "reached State Pension age on opposite sides of the 2016 cutoff."
    )
    reference = (
        "https://www.legislation.gov.uk/ukpga/2002/16/section/3ZA",
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/7A",
        "https://www.legislation.gov.uk/nisr/2003/28/regulation/7A",
    )
