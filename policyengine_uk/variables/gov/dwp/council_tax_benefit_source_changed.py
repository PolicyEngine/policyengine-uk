from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.council_tax_benefit import (
    council_tax_benefit_baseline_coverage,
    council_tax_benefit_sources,
)


class council_tax_benefit_source_changed(Variable):
    value_type = bool
    entity = BenUnit
    label = "Council Tax Benefit source would change with reformed scheme coverage"
    documentation = (
        "Whether using reformed scheme coverage would change the source of "
        "this family's Council Tax Benefit. The comparison uses the reformed "
        "claimants and distinguishes a simulated award, a reported award "
        "and no award source."
    )
    definition_period = YEAR

    def formula(benunit, period, parameters):
        return source_changed(benunit, period)


def source_changed(benunit, period):
    coverage = council_tax_benefit_baseline_coverage(benunit, period)
    if coverage is None:
        return False
    claimant = benunit("council_tax_reduction_claimant_benunit", period)
    baseline_simulated, baseline_reported = council_tax_benefit_sources(
        benunit, period, claimant, coverage
    )
    simulated, reported = council_tax_benefit_sources(benunit, period, claimant)
    return (simulated != baseline_simulated) | (reported != baseline_reported)
