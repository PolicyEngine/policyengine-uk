from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_residential_consideration(Variable):
    value_type = float
    entity = Firm
    label = "Firm chargeable consideration on dwellings at the ordinary rates"
    documentation = (
        "The consideration, other than rent, for the dwellings the firm buys in "
        "the year at the ordinary rates for buyers who are not individuals, in "
        "the nation given by firm_region. Enter what is actually charged, after "
        "reliefs and exemptions. Leave out relieved purchases (for example by "
        "social housing providers and charities, housebuilder part-exchange and "
        "group transfers) and dwellings charged at the flat rate "
        "(firm_residential_flat_rate_consideration). Also leave out dwellings "
        "in England, Northern Ireland and Wales bought subject to a lease with "
        "more than 21 years left, and leases of 7 years or less, which pay the "
        "main rates and are not modelled. A single purchase of six or more "
        "dwellings, or of mixed property, goes in "
        "firm_non_residential_consideration, less any dwelling in it that pays "
        "the Stamp Duty Land Tax flat rate, which goes in "
        "firm_residential_flat_rate_consideration (Sch 4A para 2). Do not use "
        "HMRC's value of residential purchases by non-natural persons "
        "(gov.hmrc.stamp_duty.statistics.residential.corporate.transaction_values): "
        "it includes relieved and exempt purchases, and the 2024-25 receipts "
        "are 2.75% of it, below the lowest higher rate. A sole trader is an "
        "individual, so the firm variables charge it nothing; its purchases "
        "belong in the household inputs. A partnership of individuals should "
        "leave this at 0: its partners are the purchasers (Finance Act 2003 Sch "
        "15 para 2) and can owe the higher rates, so enter the purchase in the "
        "household inputs. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2003/14/schedule/4ZA/paragraph/4",
        "https://www.legislation.gov.uk/ukpga/2003/14/schedule/4A/paragraph/2",
        "https://www.legislation.gov.uk/ukpga/2003/14/schedule/15/paragraph/2",
        "https://www.legislation.gov.uk/asp/2013/11/schedule/2A/paragraph/3",
        "https://www.legislation.gov.uk/anaw/2017/1/schedule/5/paragraph/20",
    )
