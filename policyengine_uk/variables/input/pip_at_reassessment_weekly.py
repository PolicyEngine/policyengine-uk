from policyengine_uk.model_api import *


class pip_at_reassessment_weekly(Variable):
    value_type = float
    entity = Person
    label = "Weekly PIP award at DLA reassessment"
    definition_period = YEAR
    unit = GBP
    default_value = -1
    documentation = (
        "Enter the combined weekly daily living and mobility award in pounds "
        "at reassessment. For weeks recalculated under regulation 12(3), "
        "use the increased award in a separate calculation. Without an "
        "entry the supplement is zero. Each person "
        "keeps their last entry, including zero, when a later year is omitted "
        "(-1). Annual PIP receipts cannot establish the original weekly award."
    )
    reference = "https://www.legislation.gov.uk/nisr/2016/250/regulation/8"
