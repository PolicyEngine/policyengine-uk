from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_apd_passengers_domestic_reduced(Variable):
    value_type = float
    entity = Firm
    label = "Air passenger duty chargeable passengers, domestic, reduced rate"
    documentation = (
        "Chargeable passengers the firm carried as aircraft operator in the "
        "year on a journey ending in the United Kingdom (s.30(1B); before 1 "
        "April 2023 such a journey paid the band A rate), travelling in "
        "standard class, the only or lowest class with a seat pitch of no "
        "more than 40 inches, on every flight (s.30 paragraph (a), "
        "(10)-(12)). Chargeable passengers only (Finance Act 1994 ss.28, "
        "31): leave out exempt passengers (children under 16 (s.31(4), "
        "(4ZA)), transit, connected flights, pleasure flights of 60 minutes "
        "or less (s.31(4A)), Highlands and Islands departures (s.31(4B))). "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/ukpga/1994/9/section/30",
        "https://www.legislation.gov.uk/ukpga/1994/9/section/31",
    )
