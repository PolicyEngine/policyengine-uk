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
        "Housing Benefit applicable amount. The model adds it only for the "
        "years without a two-child limit on 30 April: before 2017-18, in "
        "Northern Ireland also 2017-18, and from 2025-26 under the "
        "pension-age regulations and 2026-27 under the working-age ones, every "
        "child counts. In the limited years between, this is nil: "
        "the number of children counted depended on which children kept "
        "protection from 2017 and on the family's Child Tax Credit award, "
        "which the model does not know. The child disability premiums and the "
        "family premium are separate."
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
        great_britain = p.all_children_included.great_britain
        northern_ireland = p.all_children_included.northern_ireland
        country = benunit.household("country", period)
        in_northern_ireland = country == country.possible_values.NORTHERN_IRELAND
        all_children_included = where(
            benunit("housing_benefit_pension_age_regulations_apply", period),
            where(
                in_northern_ireland,
                northern_ireland.pension_age,
                great_britain.pension_age,
            ),
            where(
                in_northern_ireland,
                northern_ireland.working_age,
                great_britain.working_age,
            ),
        )
        children = benunit.sum(
            benunit.members("is_child_or_young_person_for_legacy_benefits", period)
        )
        return (
            all_children_included * children * p.child_or_young_person * WEEKS_IN_YEAR
        )
