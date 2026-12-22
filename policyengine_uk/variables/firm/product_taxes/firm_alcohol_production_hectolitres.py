from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_alcohol_production_hectolitres(Variable):
    value_type = float
    entity = Firm
    label = "Alcohol duty small producer relevant production amount"
    documentation = (
        "The relevant production amount for small producer relief (Finance "
        "(No. 2) Act 2023 s.59(3)-(4)): hectolitres of alcohol in alcoholic "
        "products of every strength produced in the previous production "
        "year (1 February to 31 January, s.54(4)) on the producer's "
        "premises, aggregated over the production group for group premises, "
        "or the current year's estimate if that is nil. For fiscal year Y, "
        "supply the production in the production year from 1 February Y-1 "
        "to 31 January Y; products produced from 1 February Y+1 use the "
        "next year's amount, which is not modelled. Supplied, not derived "
        "from the year's duty quantities. With 0, no relief is given. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/ukpga/2023/30/section/57",
        "https://www.legislation.gov.uk/ukpga/2023/30/section/59",
    )
