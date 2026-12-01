from policyengine_uk.model_api import *


class uc_board_or_lodging_payee_is_excluded_relative(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Board or lodging rent is owed to an excluded resident relative for Universal Credit"
    documentation = (
        "Set this for the payer of board or lodging rent if the payee lives in "
        "the accommodation and is the claimant’s partner, a child or qualifying "
        "young person for whom the claimant or their partner is responsible, "
        "or a close relative of any of those people or of the claimant."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/2/paragraph/5",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/2/paragraph/5",
    )
