from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_is_wales_post_office(Variable):
    value_type = bool
    entity = Firm
    label = "Firm's property meets the Welsh post office conditions"
    documentation = (
        "Whether the firm's property in Wales is used wholly or partly as a "
        "post office and meets the post office conditions of WSI 2017/1229 "
        "art 9. Applies to all the firm's properties."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/wsi/2017/1229/article/11",
        "https://businesswales.gov.wales/non-domestic-rates-small-business-rates-relief",
    )
