from policyengine_uk.model_api import *


class married_couples_allowance(Variable):
    value_type = float
    entity = Person
    label = "Married Couple's Allowance amount"
    reference = [
        dict(
            title="Income Tax Act 2007 s. 43",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/43",
        ),
        dict(
            title="Income Tax Act 2007 s. 45",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/45",
        ),
        dict(
            title="Income Tax Act 2007 s. 46",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/46",
        ),
        dict(
            title="Income Tax Act 2007 s. 47",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/47",
        ),
        dict(
            title="Income Tax Act 2007 s. 48",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/48",
        ),
        dict(
            title="Income Tax Act 2007 s. 49",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/49",
        ),
    ]
    documentation = (
        "Supply the annual allowance amount after applying the eligibility, income "
        "taper and any applicable allocation between spouses or civil partners. The "
        "model uses the amount to calculate the 10% tax reduction."
    )
    definition_period = YEAR
    unit = GBP
