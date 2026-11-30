from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._legacy import (
    normal_gross_income_non_dep_deduction,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_newham_area,
)


class newham_council_tax_reduction_individual_non_dep_deduction(Variable):
    value_type = float
    entity = Person
    label = "Individual non-dependant deduction for Newham Council Tax Reduction"
    definition_period = YEAR
    unit = GBP
    reference = "https://www.newham.gov.uk/downloads/file/10753/council-tax-reduction-scheme-2026"
    defined_for = "council_tax_reduction_individual_non_dep_deduction_eligible"

    def formula(person, period, parameters):
        ctr = parameters(period).gov.local_authorities.newham.council_tax_reduction
        household = person.household
        # Each claimant's own scheme decides whether their award uses this.
        in_scheme_area = is_newham_area(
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
