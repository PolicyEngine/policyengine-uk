from policyengine_uk.model_api import *
from policyengine_uk.utils.childcare import (
    term_parameter_instants,
    working_parent_term_hours,
)


class extended_childcare_entitlement_term_share(Variable):
    value_type = float
    entity = Person
    label = (
        "share of the year's terms after a child reaches the working parent minimum age"
    )
    documentation = (
        "The share of the year's three terms, beginning on 1 April and 1 "
        "September of the year and 1 January of the next, that begin after "
        "the day the child attains the minimum age for the working parent "
        "entitlement and in which the law gives hours at the child's age, "
        "each term a third of the year. The minimum age and the hours are "
        "those in force in each term: none before 1 September 2017, and "
        "nine months in place of two years from 1 September 2024. A child is eligible "
        "from the first 1 January, 1 April or 1 September after the day its "
        "declaration has effect (SI 2022/1134 reg 27(1)(a)), which for a "
        "declaration made in advance is the day the child attains the "
        "minimum age (regs 13(2)(a), 20(a) and 25(1)); before December 2022 "
        "SI 2016/1257 reg 35(3) set the same dates from the third birthday. "
        "The day comes from date_of_birth, or from age and "
        "months_since_last_birthday, which in simulations built from data "
        "spread each single year of age over the year. So some children "
        "aged 0 in the middle of the year qualify from the autumn or spring "
        "term, and some aged 1 only from the autumn term."
    )
    definition_period = YEAR
    unit = "/1"
    reference = (
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/13",
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/20",
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/25",
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/27",
        "https://www.legislation.gov.uk/uksi/2016/1257/regulation/35/made",
        "https://www.legislation.gov.uk/uksi/2017/785/made",
        "https://www.legislation.gov.uk/uksi/2023/1330/regulation/2/made",
    )

    def formula(person, period, parameters):
        hours = working_parent_term_hours(person, period, parameters)
        return sum(term_hours > 0 for term_hours in hours) / len(hours)


def foster_term_fraction(person, period, parameters):
    """Fraction of otherwise payable terms after SI 2018/794 commenced.

    In 2018 all working parent places were for ages three and four, with
    the same hours and rate each term. Prorate both the total and top-up
    over the intersection with birthday and school terms.
    """
    active = [
        parameters(
            instant
        ).gov.dfe.extended_childcare_entitlement.foster_children_eligible
        for instant in term_parameter_instants(period.start.year)
    ]
    if all(active) or not any(active):
        return float(active[0])
    hours = working_parent_term_hours(person, period, parameters)
    school = np.rint(
        person("early_years_term_share_before_school", period) * len(hours)
    )
    terms = [(weekly > 0) & (index < school) for index, weekly in enumerate(hours)]
    return sum(term & enabled for term, enabled in zip(terms, active)) / max_(
        sum(terms), 1
    )


def apply_foster_start(value, person, period, parameters):
    foster_child = person("is_looked_after_by_local_authority", period)
    if not np.any(foster_child):
        return value
    fraction = foster_term_fraction(person, period, parameters)
    return where(foster_child, value * fraction, value)
