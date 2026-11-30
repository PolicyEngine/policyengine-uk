from policyengine_uk.model_api import *


class blind_persons_allowance(Variable):
    value_type = float
    entity = Person
    label = "Blind Person's Allowance"
    documentation = "Supply the annual Blind Person’s Allowance the taxpayer can claim."
    definition_period = YEAR
    reference = dict(
        title="Income Tax Act 2007 s. 38",
        href="https://www.legislation.gov.uk/ukpga/2007/3/section/38",
    )
    unit = GBP
