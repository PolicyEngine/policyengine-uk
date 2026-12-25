from policyengine_uk.model_api import *


class ni_pip_supplementary_payment_weeks(Variable):
    value_type = int
    entity = Person
    label = "Weeks due for the Northern Ireland PIP supplementary payment"
    definition_period = YEAR
    default_value = 0
    documentation = (
        "Enter 0 to 53 qualifying weeks in this tax year. Count from the day "
        "after DLA or Part 2 payments end, up to one year from the start of "
        "Part 2 if applicable, otherwise from the start of Part 3. Exclude "
        "ineligible periods including absence, institutional stays and custody "
        "under regulations 23 to 29. Include only weeks through 31 March 2028."
    )
    reference = "https://www.legislation.gov.uk/nisr/2016/250/regulation/11"
