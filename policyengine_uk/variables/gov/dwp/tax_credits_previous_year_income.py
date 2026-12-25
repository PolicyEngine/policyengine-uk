from policyengine_uk.model_api import *


class tax_credits_previous_year_income(Variable):
    value_type = float
    entity = BenUnit
    label = "Previous year's income for tax credits"
    documentation = (
        "The claimant's, or joint claimants' combined, income for the tax "
        "year before this one, counted as tax_credits_current_year_income "
        "counts this year's. It is not the whole family's income: leave out "
        "children. Enter it for the year of the award. The default, -1, means "
        "it is not known: the income test then reads the current year's "
        "income, as if income had not changed. It applies only to the year it "
        "is entered for."
    )
    definition_period = YEAR
    default_value = -1
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2002/21/section/7"
