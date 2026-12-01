from policyengine_uk.model_api import *


class uc_disabled_child_has_no_qualifying_award(Variable):
    value_type = bool
    entity = Person
    label = "Recorded absence of a qualifying disability benefit for Universal Credit"
    definition_period = YEAR
    documentation = (
        "Set this when the person has no qualifying DLA, PIP or equivalent "
        "Scottish entitlement for the period. It overrides award categories "
        "and cash proxies. The separate blindness and general disability "
        "flags still apply."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/24/2",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/25/2",
    )

    def formula(person, period, parameters):
        return person.filled_array(False, dtype=bool)
