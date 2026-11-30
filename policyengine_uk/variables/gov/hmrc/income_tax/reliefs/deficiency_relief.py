from policyengine_uk.model_api import *


class deficiency_relief(Variable):
    label = "Claimed life policy or contract deficiency"
    documentation = (
        "Supply the deficiency calculated under sections 540 and 541 for an "
        "eligible claim under section 539. The model uses this amount to "
        "calculate the Step 6 tax reduction."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = [
        dict(
            title="Income Tax (Trading and Other Income) Act 2005 s. 539",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/539",
        ),
        dict(
            title="Income Tax (Trading and Other Income) Act 2005 s. 540",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/540",
        ),
        dict(
            title="Income Tax (Trading and Other Income) Act 2005 s. 541",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/541",
        ),
    ]
