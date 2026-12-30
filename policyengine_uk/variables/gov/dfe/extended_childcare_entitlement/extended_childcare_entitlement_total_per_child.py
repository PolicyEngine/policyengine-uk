from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dfe.extended_childcare_entitlement.extended_childcare_entitlement_term_share import (
    apply_foster_start,
)
from policyengine_uk.utils.childcare import (
    childcare_term_value,
    term_parameter_instants,
    annual_rows,
    working_parent_term_hours,
)


class extended_childcare_entitlement_total_per_child(Variable):
    value_type = float
    entity = Person
    label = "total working parent childcare entitlement for this child"
    documentation = (
        "The annual value of this participating child's total funded working "
        "parent hours, before allocating the first hours to any applicable "
        "universal or targeted programme. Limited by the statutory age "
        "schedule, the child's usage and the family's usage cap, over the "
        "terms the child is old enough for and not yet at school. Native "
        "awards intersect those terms and use the same qualifying-age "
        "funding proxy as base hours in each common term, with the hours in "
        "force in that term and the annual funding-year schedule. Supplied "
        "shares retain their original annual calculation for that child."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "extended_childcare_entitlement_eligible"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2016/5/section/1",
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/27",
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/44",
        "https://www.legislation.gov.uk/uksi/2023/1330/regulation/2/made",
    )

    def formula(person, period, parameters):
        annual = annual_rows(person, period)
        if not annual.any():
            return childcare_term_value(person, period, parameters, "working")
        # Opaque annual inputs retain the complete original valuation route.
        p = parameters(period).gov.dfe
        age = person("age", period)
        qualifying_child = person(
            "extended_childcare_entitlement_qualifying_child", period
        )
        usage_cap = min_(
            person("max_free_entitlement_hours_used", period),
            person.benunit("maximum_extended_childcare_hours_usage", period),
        )
        # An annual share names no terms, so it takes one level of hours: the
        # average over the terms in which the law gives this child any.
        by_term = [
            min_(hours, usage_cap)
            for hours in working_parent_term_hours(person, period, parameters)
        ]
        terms = sum(hours > 0 for hours in by_term)
        # A child given a share but too young for every term takes the hours
        # of the minimum age, in the first term the law gives any.
        level = np.zeros(person.count)
        for instant in term_parameter_instants(period.start.year):
            in_force = parameters(instant).gov.dfe.extended_childcare_entitlement
            hours = in_force.hours.calc(max_(age, in_force.young_child_minimum_age))
            level = where(level > 0, level, hours)
        hours_used = qualifying_child * where(
            terms > 0, sum(by_term) / max_(terms, 1), min_(level, usage_cap)
        )
        term_share = person("extended_childcare_entitlement_term_share", period)
        before_school = person("early_years_term_share_before_school", period)
        value = (
            hours_used
            * p.weeks_per_year
            * term_share
            * before_school
            * p.childcare_funding_rate.calc(age)
        )
        value = apply_foster_start(value, person, period, parameters)
        if annual.all():
            return value
        return where(
            annual, value, childcare_term_value(person, period, parameters, "working")
        )
