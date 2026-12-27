from policyengine_uk.model_api import *


class charitable_investment_gifts(Variable):
    value_type = float
    entity = Person
    label = "Gifts of qualifying investment or property to charities"
    documentation = (
        "Gifts of listed shares, fund units, land or buildings to a charity, for "
        "which Income Tax relief is claimed (ITA 2007 ss. 431 to 434). Leave out "
        "a gift for which no relief is claimed, or enter "
        "relievable_investment_gifts as 0 beside it. Gift Aid has its own input."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2007/3/section/431"
