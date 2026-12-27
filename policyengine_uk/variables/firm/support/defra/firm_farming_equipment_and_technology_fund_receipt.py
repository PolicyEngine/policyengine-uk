from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_farming_equipment_and_technology_fund_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Farming Equipment and Technology Fund grants received by the firm"
    documentation = (
        "Farming Equipment and Technology Fund (FETF) 2026 grants, which "
        "the Rural Payments Agency pays from Exchequer funds towards "
        "equipment in England. This is an amount supplied, not a computed "
        "rule: its item lists run to dozens of items on three pages, so the "
        "firm supplies the total received in the year. Grant-funded "
        "spending may also reduce the capital allowances the firm can claim "
        "(expenditure met by a public grant); that is not modelled. The "
        "receipt is not netted off any tax. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/publications/farming-equipment-and-technology-fund-fetf-2026-closed/apply-for-the-farming-equipment-and-technology-fund-fetf-2026"
