from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._legacy import (
    is_full_time_student_non_dep,
    normal_gross_income_non_dep_deduction,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_westminster_area,
)


class westminster_council_tax_reduction_individual_non_dep_deduction(Variable):
    value_type = float
    entity = Person
    label = "Individual non-dependant deduction for Westminster Council Tax Support"
    documentation = (
        "The annualised individual deduction under Westminster's working-age "
        "scheme. The model uses reported full-time education and retains "
        "enrolment as a proxy for the full-time student exemption."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.westminster.gov.uk/sites/default/files/media/documents/council-tax-support-scheme-for-2026-27.pdf"
    defined_for = "council_tax_reduction_individual_non_dep_deduction_eligible"

    def formula(person, period, parameters):
        ctr = parameters(period).gov.local_authorities.westminster.council_tax_reduction
        household = person.household
        # Each claimant's own scheme decides whether their award uses this.
        in_scheme_area = is_westminster_area(
            household("local_authority", period),
            household("country", period),
        )
        return normal_gross_income_non_dep_deduction(
            person,
            period,
            ctr,
            in_scheme_area,
            exempt_uc_no_earned_income=True,
            additional_full_time_student_evidence=is_full_time_student_non_dep(
                person, period
            ),
        )
