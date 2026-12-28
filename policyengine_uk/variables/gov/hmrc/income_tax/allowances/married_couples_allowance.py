from policyengine_uk.model_api import *


class married_couples_allowance(Variable):
    value_type = float
    entity = Person
    label = "Married Couple's Allowance for the year, entered as an amount"
    documentation = (
        "The amount on which the person's tax reduction is worked out, entered "
        "by hand. Use it where the model does not work the allowance out: the "
        "couple shares the minimum amount or transfers unused relief, married "
        "during the year, or has equal incomes and has chosen who gets it. To "
        "have the model work it out, enter claims_married_couples_allowance "
        "instead (married_couples_allowance_from_claim). An amount entered for "
        "one year carries forward to later years, like other inputs."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ukpga/2007/3/section/45",
        "https://www.legislation.gov.uk/ukpga/2007/3/section/46",
    )
    unit = GBP
