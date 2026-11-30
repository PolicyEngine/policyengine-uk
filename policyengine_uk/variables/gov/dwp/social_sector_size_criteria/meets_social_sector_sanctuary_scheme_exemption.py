from policyengine_uk.model_api import *


class meets_social_sector_sanctuary_scheme_exemption(Variable):
    value_type = bool
    entity = BenUnit
    label = "Qualifies for the sanctuary scheme exemption"
    documentation = "Whether a claimant meets the evidence, domestic violence and residence conditions for the sanctuary scheme exemption."
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2021/991/made",
        "https://www.legislation.gov.uk/nisr/2021/248/made",
    )
