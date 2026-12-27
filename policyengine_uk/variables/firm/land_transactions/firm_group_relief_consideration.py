from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_group_relief_consideration(Variable):
    value_type = float
    entity = Firm
    label = (
        "Firm non-residential consideration exempt under group or reconstruction relief"
    )
    documentation = (
        "The part of firm_non_residential_consideration paid in transactions "
        "that are exempt from the land transaction tax of the firm's nation "
        "under group relief or reconstruction relief, claimed on the return. "
        "Group relief: the seller and the firm are companies in the same "
        "group at the effective date, one the 75% subsidiary of the other or "
        "both of a third company, tested on ordinary share capital, profits "
        "and assets (Finance Act 2003 Sch 7 para 1; Land and Buildings "
        "Transaction Tax (Scotland) Act 2013 Sch 10 paras 2, 43 and 44; Land "
        "Transaction Tax and Anti-avoidance of Devolved Taxes (Wales) Act "
        "2017 Sch 16 paras 2 and 3). Leave out a transaction the relief does "
        "not reach: one under arrangements for someone to get control of the "
        "firm but not of the seller, for consideration to be given or "
        "received by an outsider, or for the two to leave the group, or one "
        "not for bona fide commercial reasons or with a main purpose of "
        "avoiding tax (FA 2003 Sch 7 para 2 and the Scottish and Welsh "
        "equivalents). Reconstruction relief: the firm takes over a company's "
        "undertaking under a scheme of reconstruction for non-redeemable "
        "shares issued to all its shareholders in the same proportions (FA "
        "2003 Sch 7 para 7; LBTT Act Sch 11 para 2; LTT Act Sch 17 para 2). "
        "Include these transactions in firm_non_residential_consideration and "
        "firm_n_non_residential_purchases, and count them in "
        "firm_n_group_relief_transactions; their lease rent goes in "
        "firm_group_relief_lease_npv. The firm then pays tax only on the "
        "rest. Dwellings are not covered: firm_residential_consideration "
        "already leaves relieved purchases out. Tax charged when a relief is "
        "withdrawn later goes in firm_land_transaction_relief_withdrawal_tax. "
        "Defaults to 0, which leaves the tax unchanged."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2003/14/schedule/7",
        "https://www.legislation.gov.uk/asp/2013/11/schedule/10",
        "https://www.legislation.gov.uk/asp/2013/11/schedule/11",
        "https://www.legislation.gov.uk/anaw/2017/1/schedule/16",
        "https://www.legislation.gov.uk/anaw/2017/1/schedule/17",
    )
