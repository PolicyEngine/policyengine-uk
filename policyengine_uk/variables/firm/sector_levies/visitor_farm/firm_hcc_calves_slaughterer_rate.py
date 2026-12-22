from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_hcc_calves_slaughterer_rate(Variable):
    value_type = float
    entity = Firm
    label = "Welsh red meat levy (Hybu Cig Cymru) rate: calves slaughterer or exporter"
    documentation = (
        "Welsh red meat levy (Hybu Cig Cymru) rate per head, calves slaughterer "
        "or exporter, for the model year, in pounds (so £0.10 is 0.1). The rate "
        "is determined by the Welsh Ministers and collected by Hybu Cig Cymru "
        "(Red Meat Industry (Wales) Measure 2010 Sch 2 para 3), so it is "
        "supplied by the firm; it is not fixed in law. HCC's published rates "
        "from 1 April 2026: £0.10 per head. The formula caps it at the legal "
        "maximum of £0.50 (Red Meat Industry (Wales) Measure 2010 Sch 2 paras 5 "
        "and 6). Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    default_value = 0
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/mwa/2010/3/schedule/2/part/1",
        "https://meatpromotion.wales/en/?p=1597",
    )
