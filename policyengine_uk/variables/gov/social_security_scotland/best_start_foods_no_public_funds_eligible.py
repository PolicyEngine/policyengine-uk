from policyengine_uk.model_api import *


class best_start_foods_no_public_funds_eligible(Variable):
    label = "Meets the Best Start Foods conditions for families without access to public funds"
    documentation = (
        "Pre-assessed Best Start Foods eligibility under the alternative "
        "immigration-status, responsibility and net monthly income conditions. "
        "This route covers children and does not qualify a pregnancy on its "
        "own. Immigration status and the relevant monthly family income are "
        "not inferred."
    )
    value_type = bool
    entity = BenUnit
    definition_period = YEAR
    reference = (
        "https://www.mygov.scot/best-start-grant-best-start-foods/no-public-funds"
    )
