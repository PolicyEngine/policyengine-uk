from policyengine_uk.model_api import *


class firm_code_uplift_award_base(Variable):
    value_type = float
    entity = Firm
    label = "Tribunal awards increased for not following the Acas Code or statutory procedures"
    documentation = (
        "The total of the tribunal awards against the firm in the year, "
        "before any increase, that the tribunal increased because the "
        "firm unreasonably failed to follow the Acas Code of Practice "
        "(Great Britain) or did not complete the statutory dispute "
        "procedure (Northern Ireland). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
