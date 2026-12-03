from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import supplied_input


class uc_listed_adult_rent_payer(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Rent payer listed as the single claimant or a joint claimant"
    documentation = (
        "Supply this for each member to identify listed adult payers. The "
        "formula also accepts a supplied is_uc_single_or_joint_claimant or "
        "uc_is_ineligible_partner input. Otherwise it uses claimant and "
        "partner roles. The benefit unit’s single-claim flag alone cannot "
        "identify the claimant."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/2",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/2",
    )

    def formula(person, period, parameters):
        claimant = supplied_input(person, "is_uc_single_or_joint_claimant", period)
        if claimant is not None:
            return claimant
        claimant = person("is_claimant_or_partner", period)
        ineligible = supplied_input(person, "uc_is_ineligible_partner", period)
        return claimant if ineligible is None else claimant & ~ineligible
