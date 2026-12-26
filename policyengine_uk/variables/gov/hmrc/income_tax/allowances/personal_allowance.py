from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import (
    personal_allowance_before_election,
    statutory_marriage_allowance_value,
)


class personal_allowance(Variable):
    value_type = float
    entity = Person
    label = "Personal Allowance for the year"
    documentation = (
        "The ordinary allowance falls by half of adjusted net income above "
        "£100,000. In 2015-16 a person born before 6 April 1938 (date_of_birth "
        "with matching age on 6 October, otherwise from age and "
        "months_since_last_birthday) had "
        "£10,660 instead, less half of the income above £27,700, but no less "
        "than the tapered ordinary allowance. The model assumes everyone claims "
        "and applies the higher allowance only if neither claimant nor partner "
        "has pay, trading profits or trading losses. If no claimant is identified "
        "or a married family lacks a partner, the ordinary allowance applies. "
        "Supply is_claimant_or_partner for everyone to resolve missing roles."
    )
    unit = GBP
    definition_period = YEAR
    reference = [
        dict(
            title="Income Tax Act 2007 s. 35, s. 58",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/35",
        ),
        dict(
            title="Income Tax Act 2007 s. 37, repealed from 2016-17",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/37/2015-04-06",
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
