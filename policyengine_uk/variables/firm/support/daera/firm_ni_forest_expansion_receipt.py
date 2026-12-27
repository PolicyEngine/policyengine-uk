from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ni_forest_expansion_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Forest Expansion Scheme grants received by the firm"
    documentation = (
        "Grants under Northern Ireland's Forest Expansion Scheme paid in the "
        "year: up to 100% of eligible establishment costs over 5 years, plus "
        "an annual premium (£469 per ha) on planted land. DAERA pays them "
        "from Exchequer funds (the devolved budget). The establishment grant "
        "depends on approved costs, so the firm supplies the total. "
        "Grant-funded spending may reduce capital allowances; that is not "
        "modelled. This is an amount supplied, not a computed rule: the firm "
        "enters the amount it received, and nothing is calculated. It is not "
        "netted off any tax. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.daera-ni.gov.uk/articles/daera-forestry-grants"
