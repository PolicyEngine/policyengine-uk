from policyengine_uk.model_api import *


class firm_hm_land_registry_fees_other_paid(Variable):
    value_type = float
    entity = Firm
    label = "HM Land Registry fees not computed by a row"
    documentation = (
        "An amount supplied by the firm, not a computed rule: HM Land "
        "Registry fees other than the Scale 1 and Scale 2 registration fees "
        "and the agricultural credits and land charges rows of "
        "gov.fees.hm_land_registry: the fixed fees in Schedule 3 of the "
        "Land Registration Fee Order 2024 (official copies, searches and "
        "other services). A term of firm_statutory_fees through the fee "
        "table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.gov.uk/guidance/hm-land-registry-registration-services-fees"
    )
