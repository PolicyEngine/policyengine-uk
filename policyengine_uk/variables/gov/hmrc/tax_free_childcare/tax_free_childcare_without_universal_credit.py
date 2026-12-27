from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import supplied_input
from policyengine_uk.variables.gov.hmrc.tax_free_childcare._top_up import (
    declares_for_part_of_year,
    tax_free_childcare_top_up,
)


class tax_free_childcare_without_universal_credit(Variable):
    value_type = float
    entity = Person
    label = "Tax-Free Childcare top-up without a Universal Credit claim"
    documentation = (
        "The top-up this child would get from Tax-Free Childcare if the "
        "family did not claim Universal Credit, for as much of the year as the "
        "scheme is open to the child. A family that entered 0 in "
        "tax_free_childcare_eligible_declaration_periods has none; one that "
        "entered part of the year is weighed on the whole year. It is "
        "tax_free_childcare's amount on "
        "tax_free_childcare_eligible_without_universal_credit, and it is "
        "what forgoes_universal_credit_for_tax_free_childcare weighs "
        "against the award."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "tax_free_childcare_eligible_without_universal_credit"

    def formula(person, period, parameters):
        periods = parameters(
            period
        ).gov.hmrc.tax_free_childcare.declaration_periods_per_year
        entered = supplied_input(
            person.benunit, "tax_free_childcare_eligible_declaration_periods", period
        )
        if entered is not None:
            benunit = person.benunit
            part_of_year = declares_for_part_of_year(benunit, period, parameters)
            periods = benunit.project(where(part_of_year, periods, entered))
        eligible = person.benunit(
            "tax_free_childcare_eligible_without_universal_credit", period
        )
        return tax_free_childcare_top_up(person, period, parameters, eligible * periods)
