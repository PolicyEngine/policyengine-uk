from policyengine_uk.model_api import *
from policyengine_uk.utils.entries_for_one_year import (
    calculate_without_carrying_over,
)


class married_couples_allowance_goes_to_husband(Variable):
    value_type = bool
    entity = BenUnit
    label = "Married Couple's Allowance goes to the husband"
    documentation = (
        "Whether the couple married before 5 December 2005 and has not chosen "
        "the newer rules, so that the husband gets Married Couple's Allowance. "
        "Otherwise the spouse or civil partner with the higher net income gets "
        "it. The model does not know the date of a marriage, or a marriage "
        "from a civil partnership. The default is true, because one of the "
        "couple was at least 70 on that date. Enter false for a later "
        "marriage, for a couple that has chosen the newer rules, and for a "
        "civil partnership, also one between a man and a woman (the only "
        "exception is a marriage from before that date converted into a civil "
        "partnership, s. 45(2A), if the couple has not chosen the newer "
        "rules). It has no effect unless exactly one of the "
        "couple is a man. An entry counts only for its own tax year, like the "
        "claim: enter it for each year of a claim."
    )
    definition_period = YEAR
    default_value = True
    calculate_output = calculate_without_carrying_over
    reference = (
        "https://www.legislation.gov.uk/ukpga/2007/3/section/44",
        "https://www.legislation.gov.uk/ukpga/2007/3/section/45",
        "https://www.legislation.gov.uk/ukpga/2007/3/section/46",
    )
