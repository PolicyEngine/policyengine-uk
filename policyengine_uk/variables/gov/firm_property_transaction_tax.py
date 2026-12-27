from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_property_transaction_tax(Variable):
    value_type = float
    entity = Firm
    label = "Land transaction taxes paid by the firm on non-residential land"
    documentation = (
        "Stamp Duty Land Tax, Land and Buildings Transaction Tax and Land "
        "Transaction Tax the firm pays as purchaser on non-residential land, "
        "by the nation in firm_region. Company purchases of dwellings are "
        "not modelled."
    )
    definition_period = YEAR
    unit = GBP
    adds = [
        "firm_stamp_duty_land_tax",
        "firm_land_and_buildings_transaction_tax",
        "firm_land_transaction_tax",
    ]
