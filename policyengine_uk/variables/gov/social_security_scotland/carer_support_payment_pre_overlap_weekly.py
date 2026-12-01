from policyengine_uk.model_api import *


class carer_support_payment_pre_overlap_weekly(Variable):
    value_type = float
    entity = Person
    label = "Carer Support Payment before overlap for the award week"
    documentation = (
        "The underlying award for the week beginning on the input's Sunday, "
        "including any part-week proration. Supply the total overlapping "
        "benefits for the same Sunday, using £0 for a week with no overlap. "
        "The weekly schedule covers the Sundays that start within the fiscal "
        "year. Omit weeks with neither an award nor overlap."
    )
    definition_period = DAY
    default_value = -1
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2023/302/regulation/16"
