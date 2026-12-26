from policyengine_uk.model_api import *


class statutory_maternity_pay_average_weekly_earnings(Variable):
    value_type = float
    entity = Person
    label = "Average weekly earnings for Statutory Maternity Pay"
    documentation = (
        "Enter the qualifying tax year if different from the payment year "
        "and not established by continuing leave. "
        "Average gross weekly earnings in the eight weeks or so up to the 15th "
        "week before the week the baby is due. Under the early birth "
        "exception (birth before the 14th week before the expected birth "
        "week), use the eight weeks immediately before the birth week. "
        "Entering this, "
        "statutory_maternity_pay_continuous_employment and the weeks paid in "
        "the year makes the model work out Statutory Maternity Pay. It stays "
        "the same for all of one birth's pay, so it is not uprated."
    )
    definition_period = YEAR
    unit = GBP
    quantity_type = STOCK
    reference = (
        "https://www.legislation.gov.uk/uksi/1986/1960/regulation/4",
        "https://www.legislation.gov.uk/ukpga/1992/4/section/164",
        "https://www.legislation.gov.uk/ukpga/1992/7/section/160",
    )
