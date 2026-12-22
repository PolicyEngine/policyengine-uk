from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_reit_excessive_rights_distributions(Variable):
    value_type = float
    entity = Firm
    label = "Firm UK REIT distributions attributable to holders of excessive rights"
    documentation = (
        "For a UK real estate investment trust that made a distribution to "
        "or in respect of a holder of excessive rights without having taken"
        " reasonable steps to prevent it (CTA 2010 section 551), the sum of"
        " DO x SO and DP x SP in section 552: the profits distributed on "
        "ordinary and preference shares, each times the percentage of "
        "rights in those shares held by the holder of excessive rights (or,"
        " if less, by the recipient). Leave out distributions to excluded "
        "holders. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/551",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/552",
    )
