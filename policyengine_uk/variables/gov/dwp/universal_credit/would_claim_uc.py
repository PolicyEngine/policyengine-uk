from policyengine_uk.model_api import *


class would_claim_uc(Variable):
    value_type = bool
    entity = BenUnit
    label = "Would claim Universal Credit"
    documentation = (
        "For tax-credit history an affirmative household entry represents "
        "a Universal Credit claim actually made. Even a nil award can end "
        "Working Tax Credit unless all UC claimants have reached Pension "
        "Credit qualifying age. Enter a continuing claim again for each year. "
        "Generated stochastically in the dataset using take-up rates."
    )
    definition_period = YEAR

    # No formula - when in dataset, OpenFisca uses dataset value automatically
    # For policy calculator (non-dataset), defaults to True
    default_value = True
