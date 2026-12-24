from policyengine_uk.model_api import *


class widowed_parents_allowance_assessed_payable_weeks(Variable):
    value_type = int
    entity = Person
    label = "Weeks of Widowed Parent's Allowance payable in the year"
    documentation = (
        "The number of weeks in this model year for which the allowance is "
        "due, whenever it is paid: 52 for a whole year. Stop counting when "
        "Child Benefit ends, at State Pension age, or at a new marriage, "
        "civil partnership or live-in partner. A claim can go back three "
        "months. The weeks are paid only in the year they are entered for."
    )
    definition_period = YEAR
    unit = "week"
    quantity_type = STOCK
    default_value = 0
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/4/section/39A",
        "https://www.legislation.gov.uk/uksi/1987/1968/regulation/19",
    )
