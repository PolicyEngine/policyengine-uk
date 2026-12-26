from policyengine_uk.model_api import *
from policyengine_uk.utils.assessed_esa_award import child_rate_weeks, partial_esa_weeks


class child_benefit_respective_amount(Variable):
    label = "Child Benefit (respective amount)"
    documentation = "The amount of this benefit unit's Child Benefit which is in respect of this person"
    entity = Person
    definition_period = MONTH
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/4/part/IX",
        "https://www.legislation.gov.uk/uksi/2006/965/regulation/2",
    )
    defined_for = "is_child_benefit_payable_for_person"

    def formula(person, period, parameters):
        eligible = True
        if parameters(
            period
        ).gov.contrib.ubi_center.basic_income.interactions.withdraw_cb:
            eligible &= (
                person.benunit.sum(person("basic_income", period.this_year)) == 0
            )
        index = person("child_benefit_child_index", period.this_year)
        child_benefit = parameters(period).gov.hmrc.child_benefit.amount
        weeks = WEEKS_IN_YEAR - partial_esa_weeks(person, period.this_year)
        first = child_rate_weeks(person, period.this_year, index)
        amount = (
            first * child_benefit.eldest + (weeks - first) * child_benefit.additional
        )
        return eligible * amount / MONTHS_IN_YEAR
