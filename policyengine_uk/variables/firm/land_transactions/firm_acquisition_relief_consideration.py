from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_acquisition_relief_consideration(Variable):
    value_type = float
    entity = Firm
    label = "Firm non-residential consideration with acquisition relief"
    documentation = (
        "The part of firm_non_residential_consideration paid in transactions "
        "with acquisition relief: the firm, a company, takes over the "
        "all or part of another company's undertaking, where the undertaking "
        "or part acquired has as its main activity a trade that does not "
        "consist wholly or mainly of dealing in chargeable interests (land) "
        "(FA 2003 Sch 7 para 8(1) and (5A)), for non-redeemable shares "
        "issued to that company or its shareholders, with any other "
        "consideration only cash up to 10% of the shares' nominal value or "
        "the assumption of its liabilities, for bona fide commercial reasons "
        "and not mainly to avoid tax (Finance Act 2003 Sch 7 para 8; Land and "
        "Buildings Transaction Tax (Scotland) Act 2013 Sch 11 Part 3; Land "
        "Transaction Tax and Anti-avoidance of Devolved Taxes (Wales) Act "
        "2017 Sch 17 para 3). Include them in "
        "firm_non_residential_consideration and "
        "firm_n_non_residential_purchases and count them in "
        "firm_n_acquisition_relief_transactions. Their tax is limited to "
        "gov.hmrc.stamp_duty.acquisition_relief_rate (England and Northern "
        "Ireland) or gov.wra.land_transaction_tax.acquisition_relief_rate "
        "(Wales) of the consideration, and in Scotland is "
        "gov.revenue_scotland.lbtt.acquisition_relief_proportion of the tax. "
        "The model treats these transactions as having no lease rent: rent "
        "on them stays in firm_non_residential_lease_npv and is charged in "
        "full. Defaults to 0, which leaves the tax unchanged."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2003/14/schedule/7/paragraph/8",
        "https://www.legislation.gov.uk/asp/2013/11/schedule/11",
        "https://www.legislation.gov.uk/anaw/2017/1/schedule/17",
    )
