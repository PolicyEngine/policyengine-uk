from policyengine_uk.model_api import *


class housing_benefit_child_amounts(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = GBP
    label = "Housing Benefit child and young person amounts"
    documentation = (
        "Councils, and the Housing Executive in Northern Ireland, add one "
        "weekly amount for each child or young person in the family to the "
        "Housing Benefit applicable amount. In the years with a two-child "
        "limit on 30 April they add it for up to two, or for every child "
        "whose individual element the claimant's Child Tax Credit award "
        "includes, if that is more. We read an award as "
        "council_tax_reduction_pensioner_child_amounts does. We leave out the "
        "protection for families that had more than two children when the "
        "limit began and have kept the same claim since. The child "
        "disability premiums and the family premium are separate."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/22",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/22",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/3",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/20",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/4",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/20",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/4",
        "https://www.legislation.gov.uk/uksi/2017/376/made",
        "https://www.legislation.gov.uk/nisr/2017/79/made",
        "https://www.legislation.gov.uk/uksi/2024/611/made",
        "https://www.legislation.gov.uk/nisr/2024/119/made",
        "https://www.legislation.gov.uk/uksi/2026/316/made",
        "https://www.legislation.gov.uk/nisr/2026/68/made",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dwp.housing_benefit.allowances
        person = benunit.members
        child = person("is_child_or_young_person_for_housing_benefit", period)
        children = benunit.sum(child)
        country = benunit.household("country", period)
        in_northern_ireland = country == country.possible_values.NORTHERN_IRELAND
        pension_age = benunit("housing_benefit_pension_age_regulations_apply", period)
        great_britain = p.child_limit.great_britain
        northern_ireland = p.child_limit.northern_ireland
        limit = where(
            in_northern_ireland,
            where(
                pension_age, northern_ireland.pension_age, northern_ireland.working_age
            ),
            where(pension_age, great_britain.pension_age, great_britain.working_age),
        )
        counted = min_(children, limit)
        if (children > limit).any():
            # Reg 22(3) and (4) (pension age: reg 22(5B) and (5C)): the
            # children in an award of Child Tax Credit, whether or not any
            # amount is payable, where that gives more.
            award = benunit("child_tax_credit", period) > 0
            if parameters(period).gov.dwp.tax_credits.active:
                award = award | (
                    benunit("would_claim_CTC", period)
                    & benunit("is_CTC_eligible", period)
                )
            included = benunit.sum(
                child & person("is_CTC_child_element_included", period)
            )
            counted = where(award, max_(counted, included), counted)
        return counted * p.child_or_young_person * WEEKS_IN_YEAR
