from policyengine_uk.model_api import *


class firm_scottish_court_fined(Variable):
    value_type = float
    entity = Firm
    label = "Whether the firm was fined by a Scottish criminal court in the year"
    documentation = (
        "1 if firm_scottish_court_fine is above 0, otherwise 0: the number "
        "of sets of proceedings the banded victim surcharge row charges."
    )
    definition_period = YEAR
    unit = "/1"

    def formula(firm, period, parameters):
        return (firm("firm_scottish_court_fine", period) > 0) * 1.0
