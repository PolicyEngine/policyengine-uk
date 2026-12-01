import numpy as np
import pandas as pd

from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._legacy import (
    is_full_time_student_non_dep,
)


SCHEME_SUPPORTED = "council_tax_reduction_scheme_supported"
HOUSEHOLD_HAS_SIMULATED_CLAIM = "council_tax_reduction_household_has_simulated_claim"


def council_tax_benefit_baseline_coverage(benunit, period):
    simulation = benunit.simulation
    baseline = getattr(simulation, "baseline", None)
    if baseline is None or not getattr(simulation, "changed_from_baseline", True):
        return None

    baseline_benunit = baseline.populations["benunit"]
    if not baseline_benunit.count:
        return None
    supported = baseline_benunit(SCHEME_SUPPORTED, period)
    if np.array_equal(benunit.ids, baseline_benunit.ids):
        return supported

    # Rebuilding can reorder families or introduce a family with no baseline.
    positions = pd.Index(baseline_benunit.ids).get_indexer(benunit.ids)
    return where(
        positions >= 0, supported[max_(positions, 0)], benunit(SCHEME_SUPPORTED, period)
    )


def council_tax_benefit_sources(benunit, period, claimant, baseline_coverage=None):
    supported = (
        benunit(SCHEME_SUPPORTED, period)
        if baseline_coverage is None
        else baseline_coverage
    )
    use_simulated = claimant & supported
    household = benunit.members.household
    holder = household.get_holder(HOUSEHOLD_HAS_SIMULATED_CLAIM)
    if baseline_coverage is not None and period not in holder.get_input_periods(
        benunit.simulation.branch_name
    ):
        household_simulates = benunit.any(household.any(benunit.project(use_simulated)))
    else:
        household_simulates = benunit.household(HOUSEHOLD_HAS_SIMULATED_CLAIM, period)
    use_reported = ~use_simulated & (claimant | ~household_simulates)
    return use_simulated, use_reported


class council_tax_benefit(Variable):
    value_type = float
    entity = BenUnit
    label = "Council Tax Benefit"
    documentation = (
        "A family that claims gets the simulated reduction where the model "
        "simulates its own scheme, and its reported reduction otherwise. "
        "A reform uses each matched family's baseline scheme coverage to "
        "select the source. A family without a baseline match uses its current "
        "coverage. The reformed rules determine liability and simulated awards. The "
        "council_tax_benefit_source_changed flag identifies families whose "
        "source would change if it followed the reform. "
        "Where another claim in the household is simulated and pays a "
        "reduction on its share of the council tax, a jointly liable "
        "claimant's reported reduction is limited to its own share, so the "
        "two cannot together exceed the bill; the share is the one the "
        "simulated claims use. The share leaves out only people in higher "
        "education (in_HE), so where a jointly liable person it counts may be "
        "a student the law leaves out (the model's student test for "
        "non-dependants, or in_FE), the report is kept. That test reads "
        "current_education, which defaults to tertiary education at 18 and "
        "19, so with no education input a jointly liable 18- or 19-year-old "
        "keeps the cap off; part-time students and students the scheme brings "
        "back in are treated the same way. Otherwise reported reductions are "
        "kept as reported. A family that cannot claim keeps its report only "
        "if no current claimant in its household is assigned the simulated source."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/7",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/2",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/4",
    )

    def formula(benunit, period, parameters):
        coverage = council_tax_benefit_baseline_coverage(benunit, period)
        claimant = benunit("council_tax_reduction_claimant_benunit", period)
        use_simulated, use_reported = council_tax_benefit_sources(
            benunit, period, claimant, coverage
        )
        simulated = benunit("simulated_council_tax_reduction_benunit", period)
        reported = benunit("council_tax_benefit_reported", period)
        share = benunit("council_tax_reduction_joint_liability_share", period)
        # Simulated reductions paid to claims in the household.
        person = benunit.members
        simulated_claim = where(use_simulated, simulated, 0)
        paid_in_household = benunit.max(
            person.household.sum(
                person("is_benunit_head", period) * benunit.project(simulated_claim)
            )
        )
        # SI 2012/2885 Sch 1 para 7(3)-(4): a jointly liable claimant's
        # maximum reduction is on its share of the council tax. Applied only
        # beside a simulated claim that pays something, which uses the same
        # share; reports are otherwise kept.
        share_of_liability = (
            benunit.household(
                "council_tax_reduction_maximum_eligible_liability", period
            )
            * share
        )
        # Para 7(5) leaves students excluded from the scheme out of the
        # divisor. The share leaves out people in higher education (in_HE);
        # a jointly liable person it counts who may be a student (the
        # model's student test for non-dependants, or in_FE) could be left
        # out too, making the share too small, so the report is kept there.
        # The test reads current_education, whose age default puts 18- and
        # 19-year-olds in tertiary education; it does not tell full-time from
        # part-time study or find the students para 75(2) brings back in.
        counted_may_be_student = (
            person("council_tax_reduction_liable_person", period)
            & ~person("in_HE", period)
            & (is_full_time_student_non_dep(person, period) | person("in_FE", period))
        )
        share_may_count_student = (
            benunit.max(person.household.sum(counted_may_be_student)) > 0
        )
        reported_claim = where(
            claimant & (paid_in_household > 0) & (share < 1) & ~share_may_count_student,
            min_(reported, share_of_liability),
            reported,
        )
        return where(
            use_simulated, simulated_claim, where(use_reported, reported_claim, 0)
        )
