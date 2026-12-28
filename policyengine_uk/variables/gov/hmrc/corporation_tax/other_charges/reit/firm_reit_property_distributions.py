from policyengine_uk.model_api import *


class firm_reit_property_distributions(Variable):
    value_type = float
    entity = Firm
    label = "Firm UK REIT property rental profits distributed by the deadline"
    documentation = (
        "For a UK real estate investment trust, the gross amount of the "
        "year's property rental profits distributed by the filing date of the "
        "tax return, or by a later deadline HMRC set (CTA 2010 s.565). Count "
        "as made a distribution withheld to avoid the excessive rights charge "
        "(s.530(6)) and, as the model reads s.530(3) and (5), one that would "
        "be unlawful. Amount supplied. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    default_value = 0
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/530",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/565",
    )
