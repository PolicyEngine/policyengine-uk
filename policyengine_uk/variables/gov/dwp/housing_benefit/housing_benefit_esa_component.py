from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit._rent_dates import (
    hb_allowance_reader,
)


def hb_claimant(benunit, period):
    """Prefer the explicit claimant. Otherwise use the report, head or age as proxies."""
    person = benunit.members
    partners = person("is_claimant_or_partner", period)
    reported = person("housing_benefit_reported", period) > 0
    explicit = person("is_housing_benefit_claimant", period)
    priority = (
        explicit * 100_000
        + reported * 10_000
        + person("is_benunit_head", period) * 1_000
    )
    rank = person.get_rank(
        benunit, -(priority + person("age", period)), condition=partners
    )
    return partners & (rank == 0)


class housing_benefit_esa_component(Variable):
    value_type = float
    entity = BenUnit
    label = "Housing Benefit ESA component"
    definition_period = YEAR
    unit = GBP
    documentation = (
        "From 2021, the working-age applicable amount includes the support "
        "component or the saved work-related activity component. The "
        "claimant's component takes priority when both partners qualify. "
        "The disability premium takes priority over the component."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/2025-04-07",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/2017-04-02",
        "https://www.legislation.gov.uk/uksi/2017/204/schedule/2/made",
    )

    def formula_2021(benunit, period, parameters):
        allowance = hb_allowance_reader(benunit, period, parameters)
        person = benunit.members
        partners = person("is_claimant_or_partner", period)
        support = person("housing_benefit_esa_support_qualifies", period)
        saved = person("housing_benefit_esa_saved_activity_qualifies", period)
        support_rate = benunit.project(
            allowance(("esa_components", "support")) + benunit.empty_array()
        )
        saved_rate = benunit.project(
            allowance(("esa_components", "saved_work_related_activity"))
            + benunit.empty_array()
        )
        rate = where(support, support_rate, where(saved, saved_rate, 0))
        claimant_rate = benunit.max(rate * hb_claimant(benunit, period))
        family_rate = benunit.max(rate * partners)
        pension_age = benunit("housing_benefit_pension_age_regulations_apply", period)
        receives_disability_premium = (
            benunit("housing_benefit_disability_premium", period) > 0
        )
        return where(
            pension_age | receives_disability_premium,
            0,
            where(claimant_rate > 0, claimant_rate, family_rate) * WEEKS_IN_YEAR,
        )
