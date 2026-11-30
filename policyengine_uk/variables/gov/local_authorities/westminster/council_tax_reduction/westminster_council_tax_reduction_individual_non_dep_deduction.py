from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._legacy import (
    normal_gross_income_non_dep_deduction,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_westminster_area,
)


class westminster_council_tax_reduction_individual_non_dep_deduction(Variable):
    value_type = float
    entity = Person
    label = "Westminster CTR individual non-dependent deduction"
    definition_period = YEAR
    unit = GBP
    defined_for = "council_tax_reduction_individual_non_dep_deduction_eligible"

    def formula(person, period, parameters):
        ctr = parameters(period).gov.local_authorities.westminster.council_tax_reduction
        household = person.household
        # Each claimant's own scheme decides whether their award uses this.
        in_scheme_area = is_westminster_area(
            household("local_authority", period),
            household("country", period),
        )
        rates = ctr.scheme_2024_to_2025 if period.start.year in (2024, 2025) else ctr
        return normal_gross_income_non_dep_deduction(
            person,
            period,
            rates,
            in_scheme_area,
            exempt_uc_no_earned_income=True,
        )
