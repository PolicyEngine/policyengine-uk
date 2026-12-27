from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_is_wales_childcare_property(Variable):
    value_type = bool
    entity = Firm
    label = "Firm's property is registered childcare in Wales"
    documentation = (
        "Whether the firm's property in Wales is wholly used for child "
        "minding or day care by a person registered under Part 2 of the "
        "Children and Families (Wales) Measure 2010 (WSI 2017/1229 art 8). "
        "Applies to all the firm's properties."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/wsi/2017/1229/article/8",
        "https://businesswales.gov.wales/non-domestic-rates-small-business-rates-relief",
    )
