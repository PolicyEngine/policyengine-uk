from policyengine_uk.model_api import *


class firm_vmd_ma_annual_fee_paid(Variable):
    value_type = float
    entity = Firm
    label = "VMD marketing authorisation holder annual fee and other fees"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the "
        "Veterinary Medicines Directorate's graded annual fee for a "
        "marketing authorisation holder (set by formula on the previous "
        "year's UK sales and number of authorisations, capped at 0.67% of "
        "animal pharmaceutical sales), plus the direct fees per "
        "application, variation and inspection in Schedule 7 and the "
        "Northern Ireland fees. A term of firm_statutory_fees through the "
        "fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2013/2033/schedule/7"
