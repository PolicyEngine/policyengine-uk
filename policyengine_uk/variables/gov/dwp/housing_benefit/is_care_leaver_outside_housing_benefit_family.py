from policyengine_uk.model_api import *


class is_care_leaver_outside_housing_benefit_family(Variable):
    value_type = bool
    entity = Person
    label = "Care leaver whom Housing Benefit leaves out of the family"
    documentation = (
        "A 16- or 17-year-old whom the Leaving Care Act excludes from benefits "
        "(is_excluded_from_benefits_under_leaving_care_act). They are not a "
        "young person for Housing Benefit, so not in the claimant's family. "
        "They still live in the home, as a non-dependant, and need a bedroom "
        "like anyone else aged 16 or over. There is no deduction for a "
        "non-dependant under 18. The Act doesn't apply under 16, so the ordinary "
        "rules for the family and for placed children do. This "
        "also covers a looked-after 16- or 17-year-old placed with the "
        "claimant, whom Housing Benefit does not treat as placed "
        "(is_placed_child_or_young_person_for_housing_benefit)."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/19",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/19",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/17",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/17",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/3",
    )

    def formula(person, period, parameters):
        excluded = person("is_excluded_from_benefits_under_leaving_care_act", period)
        if not excluded.any():
            return excluded
        age_limit = parameters(
            period
        ).household.demographic.looked_after_child_age_limit
        return (
            excluded
            & (person("age", period) < age_limit)
            & ~person("is_child_for_child_benefit", period)
            & ~person("is_claimant_or_partner", period)
        )
