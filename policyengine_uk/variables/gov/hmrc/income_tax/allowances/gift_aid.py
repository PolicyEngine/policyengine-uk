from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import IncomeTaxPrecision


class gift_aid(IncomeTaxPrecision):
    value_type = float
    entity = Person
    label = "Expenditure under Gift Aid"
    definition_period = YEAR
    unit = GBP
    reference = dict(
        title="Income Tax Act 2007, Part 8 Chapter 2 (Gift Aid)",
        href="https://www.legislation.gov.uk/ukpga/2007/3/part/8/chapter/2",
    )
