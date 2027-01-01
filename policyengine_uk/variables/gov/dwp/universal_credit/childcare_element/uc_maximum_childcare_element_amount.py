from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_assessment_periods import assessment_period_values
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.utils.uc_september import APRIL_TO_AUGUST, PERIODS


def uc_childcare_limit_by_assessment_period(benunit, period, parameters):
    """The monthly childcare limit in each of the year's assessment periods."""
    cap = parameters(period).gov.dwp.universal_credit.elements.childcare.cap
    name = "uc_childcare_element_eligible_children"
    early = late = benunit(name, period)
    person = benunit.members
    crossing = person(PERIODS, period) == APRIL_TO_AUGUST
    if crossing.any() and not is_supplied_input(benunit, name, period, early):
        # Even with no charges, the published maximum falls in September.
        # The count includes every eligible sibling regardless of child rank.
        leaving = (
            crossing
            & person("is_before_first_september_following_16th_birthday", period)
            & ~person("is_child_for_universal_credit", period)
            & (person("uc_child_index", period) != -1)
        )
        late = early - benunit.sum(leaving)
    counts = [early] * APRIL_TO_AUGUST + [late] * (MONTHS_IN_YEAR - APRIL_TO_AUGUST)
    one_child, more_children = [
        assessment_period_values(
            benunit, period, cap[number], f"elements.childcare.cap.{number}"
        )
        for number in ("1", "2")
    ]
    return [
        select([count == 0, count == 1], [0, one], default=more)
        for count, one, more in zip(counts, one_child, more_children)
    ]


class uc_maximum_childcare_element_amount(Variable):
    value_type = float
    entity = BenUnit
    label = "Maximum Universal Credit childcare element"
    documentation = (
        "The year's limit on the childcare element: the sum of the monthly "
        "maximum amounts in regulation 36. In 2023-24 it adds two assessment "
        "periods at the amounts before 28 June 2023 and ten at those from "
        "that day, for the periods that end on or after it."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/36",
        "https://www.legislation.gov.uk/uksi/2023/593/made",
        "https://www.legislation.gov.uk/nisr/2023/90/made",
    )

    def formula(benunit, period, parameters):
        months = uc_childcare_limit_by_assessment_period(benunit, period, parameters)
        if all(np.array_equal(month, months[0]) for month in months):
            return months[0] * MONTHS_IN_YEAR
        return sum(months)
