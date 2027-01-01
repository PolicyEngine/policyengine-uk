from policyengine_uk.model_api import *


class would_claim_uc(Variable):
    value_type = bool
    entity = BenUnit
    label = "Would claim Universal Credit"
    documentation = (
        "Whether this family would claim Universal Credit if eligible. "
        "This is true where it is left out, even when the family reports a "
        "legacy award. In 2023-24 and 2024-25 a hand-entered family that "
        "leaves it out and still has a tax credit award to keep counts as "
        "having made no claim (claims_universal_credit). It gives no claim "
        "date and cannot establish when Income Support ended. A family that "
        "declines may still claim at legacy closure through "
        "would_claim_uc_at_legacy_closure. An entered yes represents a claim "
        "actually made. Even a nil award can end Working Tax Credit unless "
        "all Universal Credit claimants have reached Pension Credit "
        "qualifying age. Enter a continuing claim again for each year. "
        "Generated stochastically in the dataset using take-up rates."
    )
    definition_period = YEAR

    # No formula - when in dataset, OpenFisca uses dataset value automatically
    # For policy calculator (non-dataset), defaults to True
    default_value = True
