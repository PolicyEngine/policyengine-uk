from policyengine_uk.model_api import *


class firm_jobs_guarantee_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Jobs Guarantee funding received"
    documentation = (
        "An amount supplied, not a computed rule: Jobs Guarantee funding "
        "the firm received in the year for employing young people on "
        "Universal Credit in a guaranteed job (government funds the "
        "employment costs for up to 25 hours a week at the relevant minimum "
        "wage for six months). Placements are arranged case by case, so the "
        "firm supplies the amount. Exchequer support: a term of "
        "firm_exchequer_support_received. It is not netted off any tax. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/news/funding-for-businesses-who-give-youngsters-a-chance-as-government-ramps-up-youth-jobs-drive"
