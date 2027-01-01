from policyengine_uk.model_api import *


class maternity_allowance_weeks(Variable):
    value_type = float
    entity = Person
    label = "Weeks of Maternity Allowance"
    documentation = (
        "Enter paid weeks and the annual total in maternity_allowance, "
        "especially for lower rates. Carer's Allowance uses entered weeks "
        "only. The Scottish Carer Supplement and Carer Additional Person "
        "Payment use entered weeks to distinguish a partial deduction from "
        "a week with no Carer Support Payment. If omitted, Income Support estimates "
        "weeks at the flat rate, allowing 39 weeks per claim and 52 across "
        "claims. Above a full year's payment it spreads the total over "
        "52 weeks. Both adults' spells are assumed to end together. "
        "In a simulation of a household situation, the weeks apply only to the "
        "year they are entered for, as the allowance does."
    )
    definition_period = YEAR
    unit = "week"
    default_value = -1
    reference = "https://www.legislation.gov.uk/uksi/1987/1967/regulation/32"
