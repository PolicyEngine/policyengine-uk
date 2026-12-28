from policyengine_uk.model_api import *


class firm_home_office_civil_penalties_paid(Variable):
    value_type = float
    entity = Firm
    label = "Home Office civil penalties the firm paid"
    documentation = (
        "An amount supplied by the firm, not a computed rule: civil penalties "
        "the Home Office charged the firm for employing people without the "
        "right to work, for letting to people without the right to rent, or "
        "for carrying clandestine entrants or an unsecured vehicle. The law "
        "sets the sum case by case or only caps it, so no rate is applied and "
        "a maximum is not used. Leave out any penalty that has its own row. A "
        "term of firm_penalties_and_awards through the fee table. Defaults to "
        "0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    default_value = 0
    reference = (
        "https://www.legislation.gov.uk/ukpga/2006/13/section/15",
        "https://www.legislation.gov.uk/ukpga/1999/33/section/32",
    )
