from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_has_climate_change_agreement(Variable):
    value_type = bool
    entity = Firm
    label = "Firm holds a climate change agreement"
    documentation = (
        "Whether the supplies in the firm's climate change levy inputs are "
        "reduced-rate supplies, to a facility covered by a climate change "
        "agreement, which bear a percentage of the main rates (Finance Act 2000"
        " Sch. 6 para. 42(1)(ba) to (c)). It applies to all the firm's "
        "supplies. A firm with some facilities in an agreement and some not "
        "leaves it false and gives the agreement facilities' supplies in the "
        "firm_ccl_reduced_rate_ inputs. Defaults to false."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = False
    reference = "https://www.legislation.gov.uk/ukpga/2000/17/schedule/6/paragraph/42"
