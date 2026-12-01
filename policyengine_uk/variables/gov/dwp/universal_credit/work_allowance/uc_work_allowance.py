from policyengine_uk.model_api import *


class uc_work_allowance(Variable):
    value_type = float
    entity = BenUnit
    label = "Universal Credit work allowance"
    documentation = (
        "Under the original work-allowance rules, the highest applicable "
        "monthly amount depends on the housing costs element, responsibility "
        "for a child or qualifying young person, and limited capability for "
        "work. A member of a couple "
        "who claims as a single person uses the couple's work allowance. "
        "From 11 April 2018, qualifying Great Britain Housing Benefit for "
        "temporary accommodation selects the lower work allowance even "
        "when the Universal Credit housing costs element is zero."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/22/made",
        "https://www.legislation.gov.uk/uksi/2015/1649/made",
        "https://www.legislation.gov.uk/uksi/2018/65/regulation/6/made",
        "https://www.legislation.gov.uk/nisr/2018/92/regulation/6/made",
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "is_uc_work_allowance_eligible"

    def formula_2013_04_29(benunit, period, parameters):
        p = parameters(period).gov.dwp.universal_credit.means_test.work_allowance
        original = p.original
        person = benunit.members
        assessed_claimant = person("is_uc_assessed_claimant", period)
        is_couple = benunit.sum(assessed_claimant) == 2
        has_limited_capability = benunit.any(
            assessed_claimant & person("uc_limited_capability_for_work", period)
        )
        has_children = benunit(
            "is_responsible_for_child_or_qualifying_young_person_for_universal_credit",
            period,
        )
        has_housing_costs = benunit("uc_housing_costs_element", period) > 0
        lower = original.with_housing
        higher = original.without_housing
        couple_with_children = where(
            has_housing_costs, lower.couple_with_children, higher.couple_with_children
        )
        single_with_children = where(
            has_housing_costs, lower.single_with_children, higher.single_with_children
        )
        child_allowance = where(
            has_children,
            where(is_couple, couple_with_children, single_with_children),
            0,
        )
        capability_allowance = where(
            has_limited_capability,
            where(
                has_housing_costs, lower.limited_capability, higher.limited_capability
            ),
            0,
        )
        childless_allowance = where(has_children, 0, original.childless)
        return (
            max_(max_(child_allowance, capability_allowance), childless_allowance)
            * MONTHS_IN_YEAR
        )

    # The 2016 annual model uses the post-11-April rules sampled on 30 April.
    def formula_2016(benunit, period, parameters):
        means_test = parameters(period).gov.dwp.universal_credit.means_test
        rates = means_test.work_allowance
        country = benunit.household("country", period)
        countries = country.possible_values
        northern_ireland = country == countries.NORTHERN_IRELAND
        great_britain = ~northern_ireland & (country != countries.UNKNOWN)
        ni_rates = means_test.northern_ireland_work_allowance
        use_ni_rates = northern_ireland & ni_rates.use_separate_rates
        has_housing_costs = benunit("uc_housing_costs_element", period) > 0
        deemed_housing_costs = (
            means_test.deem_temporary_accommodation_housing_costs
            & great_britain
            & benunit("has_housing_benefit_for_temporary_accommodation", period)
        )
        lower = where(use_ni_rates, ni_rates.with_housing, rates.with_housing)
        higher = where(use_ni_rates, ni_rates.without_housing, rates.without_housing)
        return (
            where(has_housing_costs | deemed_housing_costs, lower, higher)
            * MONTHS_IN_YEAR
        )
