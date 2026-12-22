from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_residential_flat_rate_consideration(Variable):
    value_type = float
    entity = Firm
    label = "Firm chargeable consideration on dwellings at the SDLT flat rate"
    documentation = (
        "The total price of the dwellings the firm buys in the year that pay "
        "the Stamp Duty Land Tax flat rate on the whole price "
        "(gov.hmrc.stamp_duty.residential.purchase.company_flat_rate). The rate "
        "applies to a single dwelling with more than £500,000 attributable to "
        "it (more than £2,000,000 for effective dates before 20 March 2014), "
        "bought by a company, a partnership with a company member or a "
        "collective investment scheme, but not by a company acting as trustee "
        "of a settlement, nor, from 6 March 2024, by a public body. This "
        "includes such a dwelling bought with others, or with other property, "
        "in one purchase (Sch 4A para 2). The model does not test the price. "
        "Leave out relieved dwellings, for example those bought to let, develop "
        "or trade: they pay the ordinary rates, so they go in "
        "firm_residential_consideration. Stamp Duty Land Tax only: it has no "
        "effect in Scotland, or in Wales from April 2018. A partnership of "
        "individuals should leave this at 0. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2003/14/schedule/4A",
        "https://www.legislation.gov.uk/ukpga/2014/26/section/111/enacted",
    )
