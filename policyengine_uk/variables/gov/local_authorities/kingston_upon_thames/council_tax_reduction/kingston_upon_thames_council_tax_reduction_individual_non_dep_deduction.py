from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._legacy import (
    normal_gross_income_non_dep_deduction,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_kingston_upon_thames_area,
)


class kingston_upon_thames_council_tax_reduction_individual_non_dep_deduction(Variable):
    value_type = float
    entity = Person
    label = "Individual non-dependant deduction for Kingston upon Thames Council Tax Reduction"
    documentation = (
        "The model applies the weekly bands in paragraph 30A and multiplies "
        "by 52. It exempts people on a full-time course of study and recipients "
        "of qualifying income-related benefits, including Universal Credit "
        "awards based on no earnings."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.kingston.gov.uk/sites/default/files/2026-07/Council%20Tax%20Reduction%20Scheme%202026-27.pdf"
    defined_for = "council_tax_reduction_individual_non_dep_deduction_eligible"

    def formula(person, period, parameters):
        ctr = parameters(
            period
        ).gov.local_authorities.kingston_upon_thames.council_tax_reduction
        household = person.household
        # Each claimant's own scheme decides whether their award uses this.
        in_scheme_area = is_kingston_upon_thames_area(
            household("local_authority", period),
            household("country", period),
        )
        return normal_gross_income_non_dep_deduction(
            person,
            period,
            ctr,
            in_scheme_area,
            exempt_uc_no_earned_income=True,
        )
