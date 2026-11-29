from policyengine_uk.model_api import *


class welsh_ctr_equitable_life_capital(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = GBP
    quantity_type = STOCK
    label = "Equitable Life payment capital for Welsh Council Tax Reduction"
    reference = "https://www.legislation.gov.uk/wsi/2013/3029/schedule/5/paragraph/33"
    documentation = (
        "The share of part_2_capital_value that comes from Treasury "
        "payments to qualifying Equitable Life annuitants under the "
        "Age-Related Payments Regulations 2013. Welsh councils include "
        "this share in the pensioner scheme's Part 2 capital total. The "
        "formulas cap the share at part_2_capital_value and apply it only "
        "in Welsh Council Tax Reduction. The share defaults to nil."
    )
