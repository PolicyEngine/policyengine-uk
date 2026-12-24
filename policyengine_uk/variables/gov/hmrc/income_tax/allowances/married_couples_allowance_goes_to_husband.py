from policyengine_uk.model_api import *


class married_couples_allowance_goes_to_husband(Variable):
    value_type = bool
    entity = BenUnit
    label = "Married Couple's Allowance goes to the husband"
    documentation = (
        "Whether the couple married before 5 December 2005 and has not chosen "
        "the newer rules, so that the husband gets Married Couple's Allowance. "
        "Otherwise the spouse or civil partner with the higher income gets "
        "it. The default is true, because one of the couple was at least 70 "
        "on that date. It has no effect unless exactly one of the couple is "
        "a man."
    )
    definition_period = YEAR
    default_value = True
    reference = (
        "https://www.legislation.gov.uk/ukpga/2007/3/section/44",
        "https://www.legislation.gov.uk/ukpga/2007/3/section/45",
        "https://www.legislation.gov.uk/ukpga/2007/3/section/46",
    )
