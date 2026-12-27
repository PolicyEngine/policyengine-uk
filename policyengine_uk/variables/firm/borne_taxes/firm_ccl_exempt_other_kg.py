from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ccl_exempt_other_kg(Variable):
    value_type = float
    entity = Firm
    label = (
        "Exempt other taxable commodities for climate change levy, bought by the firm"
    )
    documentation = (
        "Kilograms of other taxable commodities (coal and lignite, coke and "
        "semi-coke, and petroleum coke) supplied to the firm in the year that "
        "are exempt from climate change levy because they are used in "
        "transport (Finance Act 2000 Sch. 6 para. 12), in a mineralogical or "
        "metallurgical process (para. 12A, from 1 April 2014) or other than "
        "as fuel (para. 18). They are not in the taxable supply inputs, so "
        "this input takes nothing off the levy: it feeds only the memo line "
        "firm_ccl_exemption_relief. Leave out supplies not burned in the UK "
        "or bought for resale (para. 11), supplies to electricity producers "
        "and combined heat and power stations (paras. 14 to 17, which bear "
        "carbon price support instead), supplies to producers of other "
        "commodities (para. 13), and domestic, charity and small-quantity "
        "supplies (paras. 8 and 9). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "kilogram"
    reference = "https://www.legislation.gov.uk/ukpga/2000/17/schedule/6/part/II"
