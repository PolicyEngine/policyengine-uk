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
    label = "Oxford CTR individual non-dependent deduction"
    definition_period = YEAR
    unit = GBP
    defined_for = "council_tax_reduction_individual_non_dep_deduction_eligible"

    def formula(person, period, parameters):
        ctr = parameters(period).gov.local_authorities.oxford.council_tax_reduction
        household = person.household
        # Each claimant's own scheme decides whether their award uses this.
        in_scheme_area = is_oxford_area(
            household("local_authority", period),
            household("country", period),
        )
        deduction = normal_gross_income_non_dep_deduction(
            person,
            period,
            ctr,
            in_scheme_area,
            exempt_income_based_benefits=False,
            exempt_uc_no_earned_income=False,
            use_either_partners_work=True,
        )
        # Oxford paragraph 47 includes every discount disregard, even
        # students excluded by the narrower national rule. The schemes from
        # 2024-25 say so; the model carries the rule back to earlier years.
        return where(
            person("is_disregarded_for_council_tax_discount", period),
            0,
            deduction,
        )
