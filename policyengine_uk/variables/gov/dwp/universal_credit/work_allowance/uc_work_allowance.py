from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_assessment_periods import (
    assessment_period_values,
    award_is_entered,
    rise_since_last_year,
)


def allowance_before_april_2016(benunit, period, amounts):
    """The highest amount that applies in the table until 11 April 2016.

    A member of a couple who claims as a single person has the amount for
    joint claimants (reg. 22(3)), so the partner always counts.
    """
    person = benunit.members
    claimant = person("is_uc_assessed_claimant", period)
    couple = benunit.sum(claimant) > 1
    children = benunit(
        "is_responsible_for_child_or_qualifying_young_person_for_universal_credit",
        period,
    )
    limited_capability = benunit.any(
        claimant & person("uc_limited_capability_for_work", period)
    )
    without_children = where(
        couple, amounts.couple_without_children, amounts.single_without_children
    )
    with_children = where(
        couple, amounts.couple_with_children, amounts.single_with_children
    )
    return max_(
        max_(without_children, children * with_children),
        limited_capability * amounts.limited_capability_for_work,
    )


def uc_work_allowance_by_assessment_period(benunit, period, parameters):
    """The monthly work allowance in each of the year's assessment periods. An
    award that is an input counts for the year, at the year's amount."""
    p = parameters(period).gov.dwp.universal_credit.means_test
    housing = benunit("uc_housing_costs_element", period) > 0
    eligible = benunit("is_uc_work_allowance_eligible", period)
    by_the_year = award_is_entered(benunit, period)

    def monthly(name):
        annual, path = p.work_allowance[name], f"means_test.work_allowance.{name}"
        if by_the_year:
            return [annual] * MONTHS_IN_YEAR
        first, *others = assessment_period_values(benunit, period, annual, path)
        return [first - rise_since_last_year(period, annual, path), *others]

    with_housing, without_housing = monthly("with_housing"), monthly("without_housing")
    allowances = [
        where(housing, lower, higher)
        for lower, higher in zip(with_housing, without_housing)
    ]
    before = p.work_allowance_before_april_2016
    if before.in_effect:
        first_amounts = where(
            housing,
            allowance_before_april_2016(benunit, period, before.with_housing),
            allowance_before_april_2016(benunit, period, before.without_housing),
        )
        country = benunit.household("country", period)
        in_ni = country == country.possible_values.NORTHERN_IRELAND
        allowances = [where(in_ni, month, first_amounts) for month in allowances]
    return [eligible * month for month in allowances]


class uc_work_allowance(Variable):
    value_type = float
    entity = BenUnit
    label = "Universal Credit work allowance"
    documentation = (
        "The year's work allowance: twelve times the monthly amount in "
        "regulation 22. In 2021-22 it adds one month at the amounts of "
        "2020-21, because those of 12 April 2021 are for assessment periods "
        "that begin on or after it, six at those of April 2021 and five at "
        "those of 24 November 2021, which apply to assessment periods ending "
        "on or after that day. Until 11 April 2016 "
        "(model year 2015) the amount depended on whether the claim was single "
        "or joint, and people with neither a child nor limited capability for "
        "work had one too. Universal Credit reached Northern Ireland only on "
        "27 September 2017, but the model pays it there earlier too, with the "
        "amounts from April 2016."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "is_uc_work_allowance_eligible"
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/22",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/22/2015-04-15",
        "https://www.legislation.gov.uk/uksi/2015/1649/made",
        "https://www.legislation.gov.uk/uksi/2021/162/article/33/made",
        "https://www.legislation.gov.uk/uksi/2021/1283/made",
        "https://www.legislation.gov.uk/nisr/2021/302/made",
    )

    def formula(benunit, period, parameters):
        months = uc_work_allowance_by_assessment_period(benunit, period, parameters)
        if all(np.array_equal(month, months[0]) for month in months):
            return months[0] * MONTHS_IN_YEAR
        return sum(months)
