from policyengine_uk.model_api import *


class uc_migration_indicative_amount(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    quantity_type = STOCK
    unit = GBP
    default_value = -1
    label = "Indicative monthly Universal Credit amount at migration"
    documentation = (
        "Enter the regulation 54 assessment in monthly pounds and pence "
        "for the calendar year the first assessment starts. Use "
        "migration-day facts and the rules for children, childcare, "
        "earnings and capital. Exclude the temporary £86.67 monthly standard "
        "allowance uplift (SI 2020/371 reg 3(3) and SI 2021/313 reg 2(2)). "
        "Apply the benefit cap with its exceptions before sanctions. "
        "Enter zero for a nil award and supply the maximum and "
        "income deduction. Enter the monthly amount once. The model treats "
        "-1 or an amount only in another year as missing."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/54",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/60B",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/60C",
        "https://www.legislation.gov.uk/uksi/2020/371/regulation/3",
        "https://www.legislation.gov.uk/uksi/2021/313/regulation/2",
    )

    def formula(benunit, period, parameters):
        # Suppress automatic carry-over of a different year's assessment.
        return -1
