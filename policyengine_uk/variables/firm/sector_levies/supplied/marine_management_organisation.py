from policyengine_uk.model_api import *


class firm_mmo_marine_licence_fees_other_paid(Variable):
    value_type = float
    entity = Firm
    label = "MMO marine licence fees not computed by a row"
    documentation = (
        "An amount supplied by the firm, not a computed rule: Marine "
        "licence fees in England other than the band 1 and hourly rows of "
        "gov.fees.marine_management_organisation: Cefas hours billed at "
        "£116.38 an hour, band 2 applications made before 4 January 2027 on "
        "the old fees, and fees after the CPI uprating. A term of "
        "firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/publications/marine-licensing-fees/marine-licensing-fees"
