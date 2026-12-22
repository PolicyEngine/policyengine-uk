from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ahdb_cereal_processor_other_rate(Variable):
    value_type = float
    entity = Firm
    label = "AHDB levy: cereals and oilseeds rate: cereal processor other"
    documentation = (
        "AHDB levy: cereals and oilseeds rate per tonne, cereal processor "
        "other, for the model year, in pounds (so 12p is 0.12). The rate is set "
        "by the Agriculture and Horticulture Development Board and approved by "
        "the appropriate authority (Agriculture and Horticulture Development "
        "Board Order 2008, SI 2008/576, art 6(4)), so it is supplied by the "
        "firm; it is not fixed in law. AHDB's published rates from 1 April 2024 "
        "(later rates are only in a PDF, not read): 12p per tonne. The formula "
        "caps it at the legal maximum of 12p (Agriculture and Horticulture "
        "Development Board Order 2008 (SI 2008/576) Sch 3 para 11). Defaults to "
        "0."
    )
    definition_period = YEAR
    unit = GBP
    default_value = 0
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/uksi/2008/576/schedule/3/part/3",
        "https://ahdb.org.uk/levy-increase-april-2024",
    )
