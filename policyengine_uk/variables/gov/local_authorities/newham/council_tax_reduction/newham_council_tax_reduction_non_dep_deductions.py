from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.non_dep_deduction._non_dependants import (
    charged_to_other_families,
    deduction_per_family,
)


class newham_council_tax_reduction_non_dep_deductions(Variable):
    value_type = float
    entity = BenUnit
    label = "Newham CTR non-dependent deductions"
    definition_period = YEAR
    unit = GBP

    def formula(benunit, period, parameters):
        person = benunit.members
        amounts = person(
            "newham_council_tax_reduction_individual_non_dep_deduction", period
        )
        family_deduction = deduction_per_family(benunit, period, amounts, False)
        other_families = charged_to_other_families(benunit, period, family_deduction)

        # Paragraphs 9 and 30B cover adult non-dependants in the applicant's
        # benefit unit and apportion deductions between jointly liable applicants.
        in_unit = person(
            "is_benefit_unit_non_dependant_for_council_tax_reduction", period
        )
        own_non_dependants = deduction_per_family(
            benunit, period, amounts * in_unit, False
        )
        share = benunit("council_tax_reduction_joint_liability_share", period)
        exempt = benunit(
            "council_tax_reduction_applicant_has_non_dep_exemption", period
        )
        claimant = benunit("council_tax_reduction_claimant_benunit", period)
        return where(
            exempt, 0, claimant * (other_families + own_non_dependants) * share
        )
