from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_land_transaction_relief_withdrawal_tax(Variable):
    value_type = float
    entity = Firm
    label = "Land transaction tax the firm owes on withdrawal of an earlier relief"
    documentation = (
        "An amount supplied, not computed: the land transaction tax the firm "
        "owes in the year because a relief on an earlier non-residential "
        "transaction (see firm_group_relief_consideration, "
        "firm_acquisition_relief_consideration and "
        "firm_other_exempt_consideration) is withdrawn. Group "
        "relief is withdrawn when the firm leaves the seller's group within 3 "
        "years of the effective date, or later under arrangements made in "
        "those 3 years, while it or a relevant associated company still "
        "holds the land (Finance Act 2003 Sch 7 para 3); reconstruction and "
        "acquisition relief when control of the firm changes in the same "
        "period (para 9); charities relief on a disqualifying event within 3 "
        "years (Sch 8 para 2); special tax site relief when the land is not "
        "used exclusively in a qualifying way in the control period (Sch 6C "
        "para 8). The Scottish and Welsh rules are alike (Land and "
        "Buildings Transaction Tax (Scotland) Act 2013 Sch 10 para 14 and "
        "Sch 11; Land Transaction Tax and Anti-avoidance of Devolved Taxes "
        "(Wales) Act 2017 Sch 16 para 8 and Sch 17 para 5; LBTT Act Sch 13 "
        "para 4 and LTT Act Sch 18 para 4 for charities). The tax is worked "
        "out on the original transaction at the rates then in force, for "
        "group, reconstruction and acquisition relief with the market value "
        "of the land, and the rent for a lease, as the consideration, and may "
        "be an appropriate proportion of it, so it is taken as an amount "
        "rather than worked out from this year's rates. It is added to the "
        "non-residential land transaction tax of the firm's nation. The Budget 2026 change to the winding-up "
        "exception (a change of control of the purchaser within 3 years "
        "withdraws group relief, for effective dates from 29 October 2026) "
        "is not yet law; enter tax under it only once it is. Defaults to 0; "
        "negative values count as 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2003/14/schedule/7/paragraph/3",
        "https://www.legislation.gov.uk/ukpga/2003/14/schedule/7/paragraph/9",
        "https://www.legislation.gov.uk/asp/2013/11/schedule/10",
        "https://www.legislation.gov.uk/anaw/2017/1/schedule/16",
        "https://www.gov.uk/government/publications/stamp-duty-land-tax-changes-to-group-relief/stamp-duty-land-tax-group-relief",
    )
