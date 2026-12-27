from policyengine_uk.model_api import *


class firm_tfl_private_hire_licence_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "London private hire and taxi licence fees paid to TfL"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the private "
        "hire operator, vehicle and taxi licence fees the firm paid "
        "Transport for London in the year. TfL sets these fees as the "
        "London licensing authority; the operator licence fee runs from "
        "£2,000 (up to 10 vehicles) to £2,900,000 (over 10,000 vehicles) "
        "for a licence of up to five years, so annualise it. A term of "
        "firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://tfl.gov.uk/info-for/taxis-and-private-hire/licensing/private-hire-operator-licence"
