from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_is_tobacco_or_vape_shop(Variable):
    value_type = bool
    entity = Firm
    label = "Firm's property is a tobacco or vape shop"
    documentation = (
        "Whether the firm's property is used wholly or mainly for selling "
        "tobacco, herbal smoking, vaping or nicotine products. In Scotland "
        "from 2027-28 such a shop gets no Small Business Bonus Scheme relief "
        "and no retail, hospitality and leisure relief (Scottish Budget "
        "2027-28, announced, not yet law). It applies to all the firm's "
        "properties."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = False
