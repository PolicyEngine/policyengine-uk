from policyengine_uk.model_api import *


class statutory_maternity_pay_qualifying_year(Variable):
    value_type = int
    entity = Person
    label = "Tax year of the lower earnings limit for Statutory Maternity Pay"
    documentation = (
        "Enter zero for this year's Maternity Allowance to calculate maternity "
        "pay if an earlier allowance would carry forward. A positive allowance "
        "blocks calculation for the whole year. For separate periods enter both "
        "actual annual amounts. "
        "Enter the starting year of the tax year whose lower earnings limit "
        "applies (2025 for 2025-26). Normally use the 15th week before the "
        "expected birth week. If birth before the 14th week triggers the "
        "early birth exception, use the limit in force immediately before "
        "the birth week. Enter the qualifying year for each payment year "
        "or calculated pay is zero, even for continuing leave. The "
        "model holds limits from 2014-15, and takes that year's for an earlier "
        "one."
    )
    definition_period = YEAR
    default_value = 0
    reference = (
        "https://www.legislation.gov.uk/uksi/1986/1960/regulation/4",
        "https://www.legislation.gov.uk/ukpga/1992/4/section/164",
        "https://www.legislation.gov.uk/ukpga/1992/7/section/160",
    )

    # Without a formula Core carries the previous birth's year forward.
    def formula(person, period, parameters):
        return person.filled_array(0)
