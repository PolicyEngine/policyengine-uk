from policyengine_uk.model_api import *
from policyengine_uk.utils.assessed_esa_award import child_rate_weeks, partial_esa_weeks


class uc_individual_child_element(Variable):
    value_type = float
    entity = Person
    label = "Universal Credit child element"
    documentation = "For this child, given Universal Credit eligibility"
    definition_period = YEAR
    unit = GBP

    def formula(person, period, parameters):
        p = parameters(period).gov.dwp.universal_credit.elements.child
        uc_child_index = person("uc_child_index", period)
        born_before_limit = person("uc_is_child_born_before_child_limit", period)
        exempt_from_limit = born_before_limit

        # Reform proposal: a benefit unit with any member under the age
        # threshold is exempt from the two-child limit. The exemption lifts the
        # limit only; the higher first-child amount still requires a birth
        # before the limit.
        age_exemption = (
            parameters.gov.contrib.two_child_limit.age_exemption.universal_credit(
                period
            )
        )
        if age_exemption > 0:
            is_exempt = person.benunit.any(person("age", period) < age_exemption)
            exempt_from_limit = exempt_from_limit | is_exempt

        # Reg 24A(1): the element is available for the first and second
        # children in the reg 24B order, for a third or later child who is
        # transitionally protected or has a Schedule 12 paragraph 2, 5 or 6
        # exception, and for any child with a paragraph 3 or 4 exception,
        # who is left out of the order.
        exempt_from_limit = exempt_from_limit | person(
            "uc_child_limit_exception", period
        )
        child_limit_applying = where(exempt_from_limit, inf, p.limit.child_count)
        position = person("uc_child_limit_position", period)
        within_limit = child_rate_weeks(person, period, position, child_limit_applying)
        disregarded = person("uc_child_limit_disregarded", period)
        weeks = (uc_child_index != -1) * where(
            disregarded, WEEKS_IN_YEAR - partial_esa_weeks(person, period), within_limit
        )
        first = (
            min_(weeks, child_rate_weeks(person, period, uc_child_index))
            * born_before_limit
        )
        # Without assessment dates, use the fraction of the year qualifying.
        return (
            (first * p.first.higher_amount + (weeks - first) * p.amount)
            * MONTHS_IN_YEAR
            / WEEKS_IN_YEAR
        )
