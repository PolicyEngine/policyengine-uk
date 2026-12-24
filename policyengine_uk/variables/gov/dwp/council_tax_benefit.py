from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import whole_pence
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.council_tax_reduction_joint_liability_share import (
    is_full_time_ctr_student,
    is_student_excluded_from_council_tax_reduction,
)


def _select_council_tax_benefit(
    claimant, supported, simulated, reported_claim, not_claiming
):
    """Select the same final branch for awards and source diagnostics."""
    return where(claimant, where(supported, simulated, reported_claim), not_claiming)


class council_tax_benefit(Variable):
    value_type = float
    entity = BenUnit
    label = "Council Tax Benefit"
    documentation = (
        "A family that claims gets the simulated reduction where the model "
        "simulates its own scheme, and its reported reduction otherwise. "
        "Where another liable family's scheme is simulated, whatever that "
        "family gets, a jointly liable family's report is capped at its share "
        "of the bill. If the share may count a student who should be excluded, "
        "the report stands only if the combined awards fit within the bill. A "
        "family that cannot claim keeps a reported reduction only where no "
        "claim in its household is simulated."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/7",
        "https://www.legislation.gov.uk/uksi/2012/2886/schedule/paragraph/29",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/2",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/4",
    )

    def formula(benunit, period, parameters):
        supported = benunit("council_tax_reduction_scheme_supported", period)
        simulated = benunit("simulated_council_tax_reduction_benunit", period)
        reported = benunit("council_tax_benefit_reported", period)
        claimant = benunit("council_tax_reduction_claimant_benunit", period)
        share = benunit("council_tax_reduction_joint_liability_share", period)
        household_simulates = benunit.household(
            "council_tax_reduction_household_has_simulated_claim", period
        )
        person = benunit.members
        family_head = person("is_benunit_head", period)

        def household_total(amount):
            return benunit.max(
                person.household.sum(family_head * benunit.project(amount))
            )

        liability = benunit.household(
            "council_tax_reduction_maximum_eligible_liability", period
        )
        paid_in_household = household_total((supported & claimant) * simulated)
        reports = household_total((~supported & claimant) * reported)
        # SI 2012/2885 Sch 1 para 7(3)-(5); default scheme, SI 2012/2886 Sch
        # para 29(3)-(5). The share depends on who is liable, not on what the
        # other claims come to. Enrolment alone does not show whether a course
        # is full time. Keep a report above an uncertain share only when all
        # the awards together fit within the bill, to the nearest penny.
        counted_may_be_student = (
            person("council_tax_reduction_liable_person", period)
            & ~is_student_excluded_from_council_tax_reduction(person, period)
            & (is_full_time_ctr_student(person, period) | person("in_FE", period))
        )
        share_may_count_student = (
            benunit.max(person.household.sum(counted_may_be_student)) > 0
        )
        over_the_bill = whole_pence(paid_in_household + reports) > whole_pence(
            liability
        )
        reported_claim = where(
            household_simulates
            & (share < 1)
            & (~share_may_count_student | over_the_bill),
            min_(reported, liability * share),
            reported,
        )
        not_claiming = where(household_simulates, 0, reported)
        return _select_council_tax_benefit(
            claimant, supported, simulated, reported_claim, not_claiming
        )
