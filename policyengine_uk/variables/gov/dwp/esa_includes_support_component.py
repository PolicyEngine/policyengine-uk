from policyengine_uk.model_api import *
from policyengine_uk.utils.assessed_esa_award import assessed_award_weeks


class esa_includes_support_component(Variable):
    value_type = bool
    entity = Person
    label = "ESA award included the support component"
    documentation = (
        "Whether this person's employment and support allowance includes, or "
        "included before it ended, the support component: the assessment "
        "phase ended and they have "
        "limited capability for work-related activity (Welfare Reform Act 2007 "
        "s.2(2) for the contributory allowance, s.4(4) for the income-related "
        "allowance). Surveys record this as being in the ESA support group. "
        "Datasets or users can supply it. Otherwise it is assumed for anyone "
        "who has held an ESA award of their own (has_own_esa_award), including "
        "an income-related award its abolition has ended: in the Family "
        "Resources Survey 2024-25 about nine in ten ESA recipients who answer "
        "say they are in the support group. An award worked out from entered "
        "facts (esa_contrib_use_assessed_award) includes it only with weeks in "
        "the support group in the year. Enter false for the person who holds "
        "the award if it has no support component. Once this is entered for one "
        "person, anyone left out counts as without it."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ukpga/2007/5/section/2",
        "https://www.legislation.gov.uk/ukpga/2007/5/section/4",
    )

    def formula(person, period, parameters):
        # An award worked out from entered facts says which group it is for.
        support, _, _ = assessed_award_weeks(person, period)
        known_other_group = (
            person("has_assessed_esa_contrib_award", period)
            & (support == 0)
            & (person("esa_income_reported", period) <= 0)
        )
        return person("has_own_esa_award", period) & ~known_other_group
