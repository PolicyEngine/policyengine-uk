from policyengine_uk.model_api import *


class bsp_claim_date(Variable):
    value_type = int
    entity = Person
    label = "Bereavement Support Payment claim date"
    documentation = (
        "Date of claim in YYYYMMDD format. Zero assumes a claim on the date of death, "
        "or on 9 February 2023 for a transitional claim under the Remedial Order."
    )
    definition_period = ETERNITY
    unit = "date"
    reference = "https://www.legislation.gov.uk/uksi/2017/410/regulation/2"
