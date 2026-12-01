from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._legacy import (
    normal_gross_income_non_dep_deduction,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_oxford_area,
)


class oxford_council_tax_reduction_individual_non_dep_deduction(Variable):
    value_type = float
    entity = Person
    label = "Individual non-dependant deduction for Oxford Council Tax Reduction"
    documentation = (
        "The model applies the weekly bands in paragraphs 42 to 47 and "
        "multiplies by 52. From 2025 it exempts qualifying full-time students "
        "and youth training allowance recipients. "
        "A non-dependant's income-related benefit or Universal Credit alone "
        "still allows a deduction in the working-age scheme."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2026-27"
    defined_for = "council_tax_reduction_individual_non_dep_deduction_eligible"

    def formula(person, period, parameters):
        ctr = parameters(period).gov.local_authorities.oxford.council_tax_reduction
        household = person.household
        # Each claimant's own scheme decides whether their award uses this.
        in_scheme_area = is_oxford_area(
            household("local_authority", period),
            household("country", period),
        )
        uses_qualifying_student_status = (
            ctr.non_dep_deduction.uses_qualifying_student_status
        )
        return normal_gross_income_non_dep_deduction(
            person,
            period,
            ctr,
            in_scheme_area,
            uses_qualifying_student_status=uses_qualifying_student_status,
            exempt_income_based_benefits=False,
            exempt_uc_no_earned_income=False,
        )
