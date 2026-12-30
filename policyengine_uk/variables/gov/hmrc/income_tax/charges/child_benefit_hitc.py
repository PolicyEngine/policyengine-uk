from policyengine_uk.model_api import *
from policyengine_uk.utils.child_benefit import (
    chargeable_child_benefit,
    child_benefit_charge_percentage,
    round_down_to_pounds,
)


class CB_HITC(Variable):
    value_type = float
    entity = Person
    label = "Child Benefit High-Income Tax Charge"
    documentation = (
        "The appropriate percentage of the Child Benefit received, charged on "
        "the recipient or a partner with higher adjusted net income. A young "
        "person can be entitled in their own right. Section 681C(3) "
        "rounds down the Child Benefit total and the charge to whole pounds, "
        "and the percentage to a whole number."
    )
    definition_period = YEAR
    reference = [
        dict(
            title="Income Tax (Earnings and Pensions) Act 2003 s. 681B",
            href="https://www.legislation.gov.uk/ukpga/2003/1/section/681B",
        ),
        dict(
            title="Income Tax (Earnings and Pensions) Act 2003 s. 681C",
            href="https://www.legislation.gov.uk/ukpga/2003/1/section/681C",
        ),
        dict(
            title="Income Tax (Earnings and Pensions) Act 2003 Part 10 Chapter 8",
            href="https://www.legislation.gov.uk/ukpga/2003/1/part/10/chapter/8",
        ),
    ]
    unit = GBP
    defined_for = "is_liable_for_child_benefit_charge"

    def formula(person, period, parameters):
        CB_received = chargeable_child_benefit(person, period, parameters)
        hitc = parameters(period).gov.hmrc.income_tax.charges.CB_HITC
        income = person("child_benefit_charge_income", period)
        percentage = child_benefit_charge_percentage(
            income, hitc.phase_out_start, hitc.phase_out_end
        )
        return round_down_to_pounds(percentage * CB_received)
