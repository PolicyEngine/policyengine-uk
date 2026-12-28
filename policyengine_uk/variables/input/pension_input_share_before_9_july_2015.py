from policyengine_uk.model_api import *

DAYS_FROM_6_APRIL_TO_8_JULY = 94
DAYS_IN_2015_16 = 366


class pension_input_share_before_9_july_2015(Variable):
    value_type = float
    entity = Person
    label = "Share of 2015-16 pension input made by 8 July 2015"
    documentation = (
        "The part, from 0 to 1, of the person's 2015-16 pension input amount "
        "that belongs to 6 April to 8 July 2015, the first of the two parts "
        "into which FA 2004 s. 228C splits that tax year for the annual "
        "allowance. The default spreads the input evenly over the year's 366 "
        "days, 94 of which fall in the first part. Used in 2015-16 only."
    )
    definition_period = YEAR
    unit = "/1"
    default_value = DAYS_FROM_6_APRIL_TO_8_JULY / DAYS_IN_2015_16
    reference = "https://www.legislation.gov.uk/ukpga/2015/33/schedule/4/paragraph/6"
