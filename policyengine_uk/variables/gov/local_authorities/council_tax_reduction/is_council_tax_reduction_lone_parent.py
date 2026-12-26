from policyengine_uk.model_api import *
from policyengine_uk.variables.household.demographic.country import Country


class is_council_tax_reduction_lone_parent(Variable):
    value_type = bool
    entity = BenUnit
    label = "Lone parent for Council Tax Reduction"
    documentation = (
        "A person who has no partner and who is responsible for and a member "
        "of the same household as a child or young person, under the young "
        "person definition of the Council Tax Reduction scheme that applies "
        "to the family: the Universal Credit qualifying young person in "
        "Scotland's working-age scheme from 1 April 2022, and the Child "
        "Benefit qualifying young person elsewhere. England and Wales leave "
        "a young person to whom section 6 of the Children (Leaving Care) Act "
        "2000 applies out of the family (reg. 6(3)(b) in each), but not out "
        "of the definitions of young person and lone parent (reg. 2), so an "
        "applicant with no partner who is responsible for one is still a lone "
        "parent. Scotland's pension-age scheme, and its working-age scheme "
        "before April 2022, leave them out of the definition of young person "
        "itself (reg. 4(2)(b) in each), so the applicant is not a lone "
        "parent."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/4",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/2",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/4",
        "https://www.legislation.gov.uk/ssi/2012/303/regulation/4/2022-03-31",
        "https://www.legislation.gov.uk/uksi/2012/2885/regulation/2",
        "https://www.legislation.gov.uk/uksi/2012/2885/regulation/6",
        "https://www.legislation.gov.uk/wsi/2013/3029/regulation/2",
        "https://www.legislation.gov.uk/wsi/2013/3029/regulation/6",
    )

    def formula(benunit, period, parameters):
        # The family flag leaves out a young person excluded by the Leaving
        # Care Act. Outside Scotland the lone parent definition does not, so
        # it reads the flag without that exclusion.
        in_scotland = benunit.household("country", period) == Country.SCOTLAND
        responsible = where(
            in_scotland,
            benunit(
                "is_responsible_for_child_or_young_person_for_council_tax_reduction",
                period,
            ),
            benunit(
                "is_responsible_for_child_or_young_person_for_legacy_benefits",
                period,
            ),
        )
        return benunit("is_single", period) & responsible
