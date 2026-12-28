from policyengine_uk.model_api import *


class blind_persons_allowance(Variable):
    value_type = float
    entity = Person
    label = "Blind Person's Allowance for the year, entered as an amount"
    documentation = (
        "An amount to deduct from the person's income, entered by hand. Use it "
        "where a spouse has transferred an unused part of the allowance, which "
        "the model does not work out. To have the model work the allowance out, "
        "enter claims_blind_persons_allowance instead "
        "(blind_persons_allowance_from_claim). An amount entered for one year "
        "carries forward to later years, like other inputs."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/ukpga/2007/3/section/38"
    unit = GBP
