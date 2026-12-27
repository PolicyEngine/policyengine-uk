from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_is_pub_or_live_music_venue(Variable):
    value_type = bool
    entity = Firm
    label = "Firm's property is a pub or live music venue"
    documentation = (
        "Whether the firm's property is a pub or live music venue eligible "
        "for the pubs and live music venues business rates relief in "
        "England. From 2027-28 social clubs also get the relief (Business "
        "Rates Information Letter 8/2026); set this to true for a social "
        "club from then."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = False
