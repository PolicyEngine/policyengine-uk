from policyengine_uk.model_api import *


class statutory_paternity_pay_average_weekly_earnings(Variable):
    value_type = float
    entity = Person
    label = "Average weekly earnings for Statutory Paternity Pay"
    documentation = (
        "Enter the qualifying tax year if different from the payment year "
        "and not established by continuing leave. "
        "Average gross weekly earnings in the eight weeks or so up to the 15th "
        "week before the week the baby is due. Under the early birth "
        "exception (birth before the 14th week before the expected birth "
        "week), use the eight weeks immediately before the birth week. "
        "Entering this, "
        "statutory_paternity_pay_continuous_employment and the weeks paid in "
        "the year makes the model work out Statutory Paternity Pay. It stays "
        "the same for all of one birth's pay, so it is not uprated."
    )
    definition_period = YEAR
    unit = GBP
    quantity_type = STOCK
    reference = (
        "https://www.legislation.gov.uk/uksi/2002/2822/regulation/5",
        "https://www.legislation.gov.uk/ukpga/1992/4/section/171ZA",
        "https://www.legislation.gov.uk/ukpga/1992/7/section/167ZA",
    )
