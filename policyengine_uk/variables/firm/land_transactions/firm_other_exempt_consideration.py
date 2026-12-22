from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_other_exempt_consideration(Variable):
    value_type = float
    entity = Firm
    label = "Firm non-residential consideration exempt under charities, special tax site or other reliefs"
    documentation = (
        "The part of firm_non_residential_consideration paid in transactions "
        "exempt in full from the land transaction tax of the firm's nation "
        "under a relief other than group or reconstruction relief, claimed "
        "on the return. Mainly: charities relief, where the firm is a "
        "charity that intends to hold the land for qualifying charitable "
        "purposes and the purchase is not to avoid tax (Finance Act 2003 Sch "
        "8 para 1; Land and Buildings Transaction Tax (Scotland) Act 2013 Sch "
        "13; Land Transaction Tax and Anti-avoidance of Devolved Taxes "
        "(Wales) Act 2017 Sch 18 para 3); and, for Stamp Duty Land Tax only, "
        "relief for a freeport or investment zone special tax site in "
        "England, where at least 90% of the consideration is for land the "
        "firm intends to use exclusively in a qualifying commercial way (FA "
        "2003 Sch 6C para 5), for effective dates up to the site's end date "
        "(30 September 2031 for freeport sites, 30 September 2034 for "
        "investment zone sites, HMRC SDLTM20205, which does not say whether "
        "an investment zone site connected to a freeport takes the earlier "
        "date). The model tests none of "
        "these conditions, nor the site or the date. Partial special tax "
        "site relief (10% to 90% qualifying, Sch 6C para 6) and partial "
        "charities relief for joint purchases (Sch 8 para 3A) are not "
        "modelled: leave those transactions out of this input. Another "
        "relief that exempts the whole transaction from charge, claimed on "
        "the firm's return, can go here too; one that only reduces the tax "
        "cannot. Scottish and "
        "Welsh freeport reliefs were not checked: leave them out. Include "
        "these transactions in firm_non_residential_consideration and "
        "firm_n_non_residential_purchases and count them in "
        "firm_n_other_exempt_transactions; their lease rent goes in "
        "firm_other_exempt_lease_npv. The firm then pays tax only on the "
        "rest. Tax charged when a relief is withdrawn later goes in "
        "firm_land_transaction_relief_withdrawal_tax. Dwellings are not "
        "covered: firm_residential_consideration already leaves relieved "
        "purchases out. Defaults to 0, which leaves the tax unchanged."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2003/14/schedule/8",
        "https://www.legislation.gov.uk/ukpga/2003/14/schedule/6C",
        "https://www.legislation.gov.uk/asp/2013/11/schedule/13",
        "https://www.legislation.gov.uk/anaw/2017/1/schedule/18",
        "https://www.gov.uk/hmrc-internal-manuals/stamp-duty-land-tax-manual/sdltm20205",
    )
