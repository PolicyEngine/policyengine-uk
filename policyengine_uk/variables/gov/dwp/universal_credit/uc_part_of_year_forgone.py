from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.forgoes_universal_credit_for_tax_free_childcare import (
    part_of_year_forgone,
)


class uc_part_of_year_forgone(Variable):
    value_type = int
    entity = BenUnit
    label = "Part of the year without Universal Credit, for Tax-Free Childcare"
    documentation = (
        "What a family that would claim Universal Credit forgoes to have Tax-Free "
        "Childcare: 0 for nothing, 3 for the whole year "
        "(forgoes_universal_credit_for_tax_free_childcare, which says how the "
        "family chooses) and, in 2021-22, 1 or 2 for one half of it "
        "(uc_half_year_forgone)."
    )
    definition_period = YEAR
    defined_for = "claims_universal_credit"
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/5/section/1",
        "https://www.legislation.gov.uk/ukpga/2014/28/section/11",
    )

    formula = part_of_year_forgone
