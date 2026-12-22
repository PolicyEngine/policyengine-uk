from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_qms_calves_slaughterer_rate(Variable):
    value_type = float
    entity = Firm
    label = "Quality Meat Scotland levy rate: calves slaughterer or exporter"
    documentation = (
        "Quality Meat Scotland levy rate per head, calves slaughterer or "
        "exporter, for the model year, in pounds (so £0.08 is 0.08). The rate "
        "is set by Quality Meat Scotland and approved annually by the Scottish "
        "Ministers (Quality Meat Scotland Order 2008, SSI 2008/77, art 6(4)), "
        "so it is supplied by the firm; it is not fixed in law. QMS's published "
        "rates for 1 April 2026 to 31 March 2027: £0.08 per head. The formula "
        "caps it at the legal maximum of £0.50 (Quality Meat Scotland Order "
        "2008 (SSI 2008/77) Sch 3 paras 7 and 8). Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    default_value = 0
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/ssi/2008/77/schedule/3/paragraph/7",
        "https://www.legislation.gov.uk/ssi/2008/77/schedule/3/paragraph/8",
        "https://qmscotland.co.uk/about-qms/levy-rates",
    )
