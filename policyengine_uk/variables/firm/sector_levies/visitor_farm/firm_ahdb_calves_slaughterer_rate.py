from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ahdb_calves_slaughterer_rate(Variable):
    value_type = float
    entity = Firm
    label = "AHDB levy: beef and lamb rate: calves slaughterer or exporter"
    documentation = (
        "AHDB levy: beef and lamb rate per head, calves slaughterer or "
        "exporter, for the model year, in pounds (so £0.10 is 0.1). The rate is "
        "set by the Agriculture and Horticulture Development Board and approved "
        "by the appropriate authority (Agriculture and Horticulture Development "
        "Board Order 2008, SI 2008/576, art 6(4)), so it is supplied by the "
        "firm; it is not fixed in law. AHDB's published rates from 1 April 2024 "
        "(later rates are only in a PDF, not read): £0.10 per head. The formula "
        "caps it at the legal maximum of £0.50 (Agriculture and Horticulture "
        "Development Board Order 2008 (SI 2008/576) Sch 3 para 3(8)). Defaults "
        "to 0."
    )
    definition_period = YEAR
    unit = GBP
    default_value = 0
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/uksi/2008/576/schedule/3/part/2",
        "https://ahdb.org.uk/levy-increase-april-2024",
    )
