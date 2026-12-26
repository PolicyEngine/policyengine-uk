from policyengine_uk.model_api import *


class would_claim_lone_pensioner_allowance(Variable):
    value_type = bool
    entity = Household
    label = "Would claim Lone Pensioner Allowance"
    documentation = (
        "Whether the household would apply for Lone Pensioner Allowance if "
        "eligible. A rebate is granted only on an application (regulation 5). "
        "Defaults to true for the whole year. Enter false for no claim, "
        "or supply the actual annual lone_pensioner_allowance for a partial claim."
        " Enter date_of_birth for someone turning 70 during the rating year."
        " With age alone, eligibility on 6 April applies to the whole year."
    )
    definition_period = YEAR
    default_value = True
    reference = "https://www.legislation.gov.uk/nisr/2008/124/regulation/5"
