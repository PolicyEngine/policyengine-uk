from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_scotland_forestry_grant_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Forestry Grant Scheme woodland creation grants received by the firm"
    documentation = (
        "Scotland's Forestry Grant Scheme woodland creation grants (initial "
        "planting and annual maintenance) paid in the year. Scottish Forestry "
        "pays them from Exchequer funds (the devolved budget). Entry needs "
        "approval, and the rates differ by 9 options in standard and target "
        "areas, plus Central Scotland Green Network contributions, so "
        "computing the grant would need more than six inputs. Grant-funded "
        "spending may reduce capital allowances; that is not modelled. This "
        "is an amount supplied, not a computed rule: the firm enters the "
        "amount it received, and nothing is calculated. It is not netted off "
        "any tax. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.ruralpayments.org/topics/all-schemes/forestry-grant-scheme/woodland-creation/"
