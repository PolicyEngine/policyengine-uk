from policyengine_uk.model_api import *
from policyengine_uk.utils.child_benefit import child_benefit_weeks


class child_benefit_respective_amount(Variable):
    label = "Child Benefit (respective amount)"
    documentation = (
        "The Child Benefit attributable to this person. The model spreads the "
        "weekly awards in the tax year across its twelve model months."
    )
    entity = Person
    definition_period = MONTH
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/4/section/147",
        "https://www.legislation.gov.uk/ukpga/1992/7/section/143",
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
        is_eldest = person("child_benefit_child_index", period.this_year) == 1
        child_benefit = parameters(period).gov.hmrc.child_benefit.amount
        amount = where(is_eldest, child_benefit.eldest, child_benefit.additional)
        weeks = child_benefit_weeks(period.start.year)
        return eligible * amount * weeks / MONTHS_IN_YEAR
