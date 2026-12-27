from policyengine_uk.model_api import *


class firm_salmon_fishery_assessment_paid(Variable):
    value_type = float
    entity = Firm
    label = "Salmon fishery assessment"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the fishery "
        "assessment the firm pays as proprietor of a salmon fishery to its "
        "district salmon fishery board: the board's uniform yearly rate "
        "times the fishery's rateable value in the valuation roll. A term "
        "of firm_statutory_levies through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/asp/2003/15/section/44"
