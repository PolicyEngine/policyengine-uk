from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import (
    uk_or_scottish_basic_rate,
    uses_welsh_income_tax,
    welsh_income_tax_scale,
)


class marriage_allowance_appropriate_percentage(Variable):
    value_type = float
    entity = Person
    label = "Marriage Allowance appropriate percentage"
    documentation = (
        "The rate of the Marriage Allowance tax reduction: the basic rate, or "
        "for a Scottish taxpayer the Scottish basic rate, whatever rates the "
        "person's income bears (ITA 2007 s. 55B(3)). The Scottish rates of "
        "s. 11A start in 2016-17, so before then the formula gives a Scottish "
        "taxpayer the basic rate. Section 55B(3) gives a Welsh taxpayer the "
        "Welsh basic rate."
    )
    definition_period = YEAR
    reference = [
        dict(
            title="Income Tax Act 2007 s. 55B(3)",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/55B",
        ),
        dict(
            title="Scottish Parliament motion S6M-16531 (2025-26 Scottish rates)",
            href="https://www.parliament.scot/chamber-and-committees/votes-and-motions/S6M-16531",
        ),
    ]
    unit = "/1"

    def formula(person, period, parameters):
        rates = parameters(period).gov.hmrc.income_tax.rates
        return where(
            uses_welsh_income_tax(person, period),
            welsh_income_tax_scale(rates).rates[0],
            uk_or_scottish_basic_rate(person, period, rates),
        )
