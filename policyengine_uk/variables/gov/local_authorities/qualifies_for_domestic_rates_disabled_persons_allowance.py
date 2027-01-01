from policyengine_uk.model_api import *


class qualifies_for_domestic_rates_disabled_persons_allowance(Variable):
    value_type = bool
    entity = Household
    label = "Qualifies for Disabled Person's Allowance on domestic rates"
    documentation = (
        "Whether the household's home in Northern Ireland qualifies for the "
        "rates rebate for homes with special facilities. It is false until a "
        "user or dataset sets it, because a disability benefit doesn't prove "
        "the conditions. The home must have a facility that a disabled "
        "resident needs, such as a room other than a kitchen, bathroom or "
        "lavatory used mainly by them, or an additional kitchen, bathroom or "
        "lavatory, or enough floor space for a wheelchair they need to use "
        "indoors. The facility or wheelchair must be essential or of major "
        "importance to their well-being. The household must also have applied."
    )
    definition_period = YEAR
    default_value = False
    set_input = set_input_dispatch_by_period
    reference = "https://www.legislation.gov.uk/nisi/1977/2157/article/31A"
