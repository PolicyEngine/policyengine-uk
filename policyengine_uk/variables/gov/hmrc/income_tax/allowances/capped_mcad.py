from policyengine_uk.model_api import *


class capped_mcad(Variable):
    label = "Married Couple's Allowance tax reduction after the Step 5 cap"
    documentation = (
        "The formula caps the Married Couple’s Allowance tax reduction at the Step 5 "
        "tax left after other_tax_credits. The combined other_tax_credits input can "
        "include foreign tax relief, which section 27(6) places after other Step 6 "
        "reductions."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = [
        dict(
            title="Income Tax Act 2007 s. 27(4) and (5)",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/27",
        ),
        dict(
            title="Income Tax Act 2007 s. 29(2) and (3)",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/29",
        ),
    ]

    def formula(person, period, parameters):
        tax_left = max_(
            0,
            person("income_tax_pre_charges", period)
            - person("other_tax_credits", period),
        )
        return min_(person("married_couples_allowance_deduction", period), tax_left)
