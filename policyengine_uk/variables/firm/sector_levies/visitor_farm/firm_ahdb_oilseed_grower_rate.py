from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ahdb_oilseed_grower_rate(Variable):
    value_type = float
    entity = Firm
    label = "AHDB levy: cereals and oilseeds rate: oilseed grower"
    documentation = (
        "AHDB levy: cereals and oilseeds rate per tonne, oilseed grower, for "
        "the model year, in pounds (so 94p is 0.94). The rate is set by the "
        "Agriculture and Horticulture Development Board and approved by the "
        "appropriate authority (Agriculture and Horticulture Development Board "
        "Order 2008, SI 2008/576, art 6(4)), so it is supplied by the firm; it "
        "is not fixed in law. AHDB's published rates from 1 April 2024 (later "
        "rates are only in a PDF, not read): 94p per tonne. The formula caps it "
        "at the legal maximum of 98p (Agriculture and Horticulture Development "
        "Board Order 2008 (SI 2008/576) Sch 3 para 11). Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    default_value = 0
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/uksi/2008/576/schedule/3/part/3",
        "https://ahdb.org.uk/levy-increase-april-2024",
    )
