from policyengine_uk.model_api import *


class firm_ceased_trade(Variable):
    value_type = bool
    entity = Firm
    label = "Whether the company ceased its trade at the end of the year"
    documentation = (
        "True if the company stopped carrying on its trade at the end of the "
        "year, so that the year's trading loss is a terminal loss (CTA 2010 "
        "s.39). Leave it false where s.41 bars the relief: a person outside "
        "corporation tax begins to carry on any of the trade's activities, "
        "and the cessation is part of a scheme or arrangement with a main "
        "purpose of securing the relief. Defaults to false."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/39",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/41",
    )
