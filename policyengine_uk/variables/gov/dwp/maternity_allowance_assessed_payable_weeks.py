from policyengine_uk.model_api import *


class maternity_allowance_assessed_payable_weeks(Variable):
    value_type = int
    entity = Person
    label = "Weeks of Maternity Allowance payable in the year"
    documentation = (
        "The number of weeks of the award that fall in this model year. "
        "Count only weeks she has claimed for, in her maternity allowance "
        "period, in which she cannot get Statutory Maternity Pay, is not "
        "disqualified for working and has no overlapping benefit that "
        "replaces the allowance. One pregnancy gives at most 39 weeks in "
        "all, or 14 for PARTNERS_BUSINESS, so an award that runs past 5 "
        "April needs its weeks split between the two years. The weeks are "
        "paid only in the year they are entered for."
    )
    definition_period = YEAR
    unit = "week"
    quantity_type = STOCK
    default_value = 0
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/4/section/35",
        "https://www.legislation.gov.uk/ukpga/1992/4/section/35B",
        "https://www.legislation.gov.uk/uksi/1987/416/regulation/2",
    )
