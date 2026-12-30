from policyengine_uk.model_api import *


class overseas_property_income(Variable):
    value_type = float
    entity = Person
    label = "Overseas part of property income"
    documentation = (
        "Enter the overseas profit or loss already included in property_income, "
        "the total for UK and overseas lettings before the property allowance "
        "and residential finance costs. Enter a loss as a negative amount. "
        "Leave blank only if you have never entered the overseas part. "
        "When you enter property_income for a new year, enter it again, including zero."
    )
    definition_period = YEAR
    unit = GBP
    quantity_type = FLOW
    reference = "https://www.legislation.gov.uk/ukpga/2007/3/section/118"
