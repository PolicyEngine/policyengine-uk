from policyengine_uk.model_api import *


class maternity_allowance_weeks(Variable):
    value_type = float
    entity = Person
    label = "Weeks of Maternity Allowance for Income Support"
    documentation = "Income Support spreads the annual Maternity Allowance over the whole year by default. For part-year receipt enter the number of paid weeks and the actual annual total in maternity_allowance. If both adults receive it, their paid weeks are assumed to end together."
    definition_period = YEAR
    unit = "week"
    default_value = WEEKS_IN_YEAR
    reference = "https://www.legislation.gov.uk/uksi/1987/1967/regulation/32"
