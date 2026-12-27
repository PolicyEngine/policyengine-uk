from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ssbss_mainland_calves(Variable):
    value_type = float
    entity = Firm
    label = "Eligible calves claimed under SSBSS, mainland"
    documentation = (
        "Eligible calves on the Scottish mainland the firm claims for under the Scottish "
        "Suckler Beef Support Scheme for the scheme (calendar) year: at least "
        "75% beef bred, born and kept on a Scottish holding for 30 days, with "
        "a dam meeting the calving interval (410 days or less from 2025, "
        "unless a first calf). Read by firm_scottish_suckler_beef_receipt. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "animal"
    reference = "https://www.ruralpayments.org/topics/all-schemes/scottish-suckler-beef-support-scheme/"
