from policyengine_uk.model_api import *
from policyengine_uk.variables.household.demographic.country import Country


class scottish_young_parent_top_up(Variable):
    label = "Scottish young-parent Universal Credit top-up"
    documentation = (
        "Optional Scottish Budget scenario based on the event project's "
        "illustrative design. Pays once per Universal Credit benefit unit "
        "with a dependent member aged under 18 and a claimant or partner "
        "under the chosen age. The "
        "scenario treats the top-up as a separate non-taxable payment."
    )
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = "https://github.com/PolicyEngine/uk-scottish-budget-2027-28/issues/6"

    def formula(benunit, period, parameters):
        p = parameters(period).gov.contrib.scotland.young_parent_top_up
        if not p.in_effect:
            return benunit.empty_array()
        person = benunit.members
        claimant_or_partner = person("is_claimant_or_partner", period)
        young_parent = claimant_or_partner & (person("age", period) < p.maximum_age)
        child = ~claimant_or_partner & person("age_under_18", period)
        eligible = (
            (benunit.household("country", period) == Country.SCOTLAND)
            & (benunit("universal_credit", period) > 0)
            & benunit.any(child)
            & benunit.any(young_parent)
        )
        return eligible * p.weekly_amount * WEEKS_IN_YEAR
