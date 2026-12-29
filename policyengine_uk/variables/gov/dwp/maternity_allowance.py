from policyengine_uk.model_api import *


class maternity_allowance(Variable):
    label = "Maternity Allowance"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP

    reference = "https://www.legislation.gov.uk/ukpga/1992/4/section/35"
    documentation = (
        "A positive annual Maternity Allowance, including an amount carried "
        "from last year in a dataset, prevents calculated Statutory Maternity Pay for the "
        "whole year. In a household, enter the allowance for each year paid. "
        "For separate periods enter both actual annual amounts."
    )

    adds = ["maternity_allowance_reported"]
