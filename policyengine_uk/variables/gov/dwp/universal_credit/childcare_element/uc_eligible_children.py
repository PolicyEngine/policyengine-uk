from policyengine_uk.model_api import *


class uc_childcare_element_eligible_children(Variable):
    value_type = int
    entity = BenUnit
    label = "Universal Credit childcare element eligible children"
    documentation = (
        "Number of eligible children or qualifying young persons with positive "
        "childcare charges. When charges are recorded only on the claimant "
        "or partner, the model estimates the number using all eligible children "
        "and qualifying young persons in the benefit unit."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2013/376/regulation/36"

    def formula(benunit, period, parameters):
        person = benunit.members
        eligible = person("is_eligible_for_uc_childcare_costs", period)
        has_charges = person("childcare_expenses", period) > 0
        with_charges = benunit.sum(eligible & has_charges)
        family_charges = benunit.any(person("is_uc_claimant", period) & has_charges)
        return where(
            (with_charges == 0) & family_charges,
            benunit.sum(eligible),
            with_charges,
        )
