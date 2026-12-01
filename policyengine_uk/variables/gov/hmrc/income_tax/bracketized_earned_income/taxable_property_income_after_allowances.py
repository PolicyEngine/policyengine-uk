from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax_allocation import property_income_left


class taxable_property_income_after_allowances(Variable):
    value_type = float
    entity = Person
    label = "Property income for Income Tax after allowances"
    documentation = (
        "Taxable property income less the part of the allowances it absorbs. "
        "Property income sits above other non-savings income. Where both "
        "use the same schedule, the model attributes deductions to the "
        "other income first. From 2027-28, s. 25(3A) gives other income "
        "statutory priority and s. 16A places property directly below "
        "savings. A reform that removes the priority lets deductions move "
        "between earnings and property when separate property rates apply."
    )
    definition_period = YEAR
    reference = [
        dict(
            title="Income Tax Act 2007, s. 25(3A) (from 2027-28)",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/25",
        ),
        dict(
            title="Income Tax Act 2007, s. 16A (from 2027-28)",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/16A",
        ),
    ]
    unit = GBP

    def formula(person, period, parameters):
        non_savings_after_allowances = person(
            "non_savings_income_after_allowances", period
        )
        if (
            period.start.year >= 2027
            and not parameters(period).gov.hmrc.income_tax.reliefs.other_income_first
        ):
            return property_income_left(
                person, period, parameters, non_savings_after_allowances
            )
        return min_(
            person("taxable_property_income", period), non_savings_after_allowances
        )
