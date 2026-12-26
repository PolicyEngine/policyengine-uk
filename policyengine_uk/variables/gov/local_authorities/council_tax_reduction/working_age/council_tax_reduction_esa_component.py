from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._esa import (
    esa_decisions,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._applicant import (
    working_age_adult_premium_conditions,
    working_age_applicant_or_partner,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._earnings import (
    london_disregard_schemes,
)


class council_tax_reduction_esa_component(Variable):
    value_type = float
    entity = Person
    label = "Council Tax Reduction ESA component before choosing between partners"
    definition_period = YEAR
    unit = GBP
    documentation = (
        "Schedule 3 paragraphs 18 to 24 in Merton, Newham and Kingston upon "
        "Thames. Both partners may meet the conditions for the earnings "
        "disregard, but only the applicant's component counts if both qualify. "
        "Supply a capability decision after assessment or an exception, a "
        "current support component or a converted award. For current awards, "
        "support is assumed unless a positive work decision or explicit group "
        "is supplied. An explicit support component overrides a work decision. "
        "Negative capability answers are indistinguishable from missing ones. "
        "For someone still being assessed, set esa_includes_support_component "
        "to False without a positive capability decision. If you enter this "
        "field for anyone, enter it for every ESA recipient in the simulation. "
        "Missing entries then count as False. In 2026 a Camden entry can cut "
        "a Merton recipient’s annual award from £846.16 to £93.72. An entry "
        "for a worker alone can cut a couple’s £593.20 award to zero. "
        "Credits alone do not establish a decision."
    )

    def formula(person, period, parameters):
        benunit = person.simulation.populations["benunit"]
        areas, _ = london_disregard_schemes(benunit, period, parameters)
        london = np.logical_or.reduce(areas)
        if not london.any():
            return person.empty_array()
        disability, _, _, _ = working_age_adult_premium_conditions(
            benunit, period, parameters
        )
        eligible = (
            london
            & ~disability
            & ~benunit("council_tax_reduction_working_age_has_universal_credit", period)
        )
        assessed, support = esa_decisions(person, period)
        claim = (
            (person("esa_contrib", period) > 0)
            | person("had_main_phase_esa_claim", period)
            | person("has_converted_esa_award", period)
        )
        qualifies = (
            working_age_applicant_or_partner(person, period)
            & benunit.project(eligible)
            & claim
            & assessed
        )
        p = parameters(period).gov.local_authorities
        rates = [
            council.council_tax_reduction.working_age.esa_component
            for council in (p.merton, p.newham, p.kingston_upon_thames)
        ]

        def rate(group):
            return benunit.project(select(areas, [getattr(r, group) for r in rates]))

        return (
            qualifies
            * where(support, rate("support"), rate("work_related_activity"))
            * WEEKS_IN_YEAR
        )


def selected_esa_component(benunit, period):
    """Schedule 3 paragraph 20(2). Use the benefit unit head if unnamed."""
    person = benunit.members
    amount = person("council_tax_reduction_esa_component", period)
    if not amount.any():
        return amount
    priority = 2 * person("is_council_tax_reduction_applicant", period) + person(
        "is_benunit_head", period
    )
    rank = person.get_rank(benunit, -priority, condition=amount > 0)
    return where(rank == 0, amount, 0)
