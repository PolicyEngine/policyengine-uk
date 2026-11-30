from policyengine_uk.model_api import *


class claims_blind_persons_allowance(Variable):
    value_type = bool
    entity = Person
    label = "Claims Blind Person’s Allowance"
    documentation = (
        "Whether the person makes their own claim and meets the statutory "
        "conditions in ITA 2007 s. 38, including residence and the relevant "
        "registration or inability-to-work condition."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/ukpga/2007/3/section/38"
