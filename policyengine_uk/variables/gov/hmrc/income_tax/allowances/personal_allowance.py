from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import (
    personal_allowance_before_election,
    statutory_marriage_allowance_value,
)


class personal_allowance(Variable):
    value_type = float
    entity = Person
    label = "Personal Allowance for the year"
    unit = GBP
    definition_period = YEAR
    reference = [
        dict(
            title="Income Tax Act 2007 s. 35, s. 58",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/35",
        ),
        dict(
            title="Income Tax Act 2007 s. 55B(6)",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/55B",
        ),
    ]

    def formula(person, period, parameters):
        allowance = personal_allowance_before_election(person, period, parameters)
        # A Marriage Allowance election cuts the electing spouse's allowance
        # by the transferable amount (s. 55B(6)).
        relinquished = statutory_marriage_allowance_value(
            person, "marriage_allowance_relinquished", period
        )
        return max_(0, allowance - relinquished)
