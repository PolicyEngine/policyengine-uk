from policyengine_uk.model_api import *


class young_carer_grant_last_application(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    unit = "date"
    label = "Date of last successful Young Carer Grant application"
    documentation = (
        "For the tax year being assessed, enter the YYYYMMDD application date "
        "of the last successful application. One in an earlier tax year rules "
        "out another grant until a year later. One in the tax year itself is "
        "the grant of that year. Use the application date even if payment "
        "came later. Zero means unknown: with a birthday entered, the model "
        "then assumes an application on the first possible day and one a year "
        "after each grant. For a first application, enter any day more than a "
        "year earlier, such as 20191021. "
        "Enter this separately each year, with the birthday for exact timing."
    )
    reference = "https://www.legislation.gov.uk/ssi/2019/324/regulation/7"
