from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm
from policyengine_uk.utils.land_transaction_tax import firm_transaction_tax


class firm_land_and_buildings_transaction_tax(Variable):
    value_type = float
    entity = Firm
    label = (
        "Land and Buildings Transaction Tax paid by the firm on non-residential land"
    )
    documentation = (
        "Land and Buildings Transaction Tax the firm pays as buyer or "
        "tenant on non-residential land in Scotland: the consideration other "
        "than rent (firm_non_residential_consideration) with Table B and the "
        "net present value of lease rent (firm_non_residential_lease_npv) "
        "with Table C of the Schedule to SSI 2015/126, each by slice, added "
        "together. Where the relevant rent "
        "(firm_non_residential_lease_annual_rent) reaches "
        "gov.revenue_scotland.lbtt.lease_premium_nil_band_rent_limit, the "
        "nil rate band does not apply to the consideration other than rent, "
        "which is charged from the next band (Sch 19 para 9(2) of the 2013 "
        "Act). The bands and the rent limit apply to the average of "
        "firm_n_non_residential_purchases transactions. Reliefs: "
        "transactions exempt under group relief (Sch 10 para 2) or "
        "reconstruction relief (Sch 11 para 2) "
        "(firm_group_relief_consideration, firm_group_relief_lease_npv, "
        "firm_n_group_relief_transactions) pay nothing, and the other "
        "transactions share the rest of the totals. Transactions with "
        "acquisition relief (Sch 11 para 6; "
        "firm_acquisition_relief_consideration, "
        "firm_n_acquisition_relief_transactions) pay "
        "gov.revenue_scotland.lbtt.acquisition_relief_proportion of the tax "
        "on their consideration. Tax on the withdrawal of those reliefs "
        "(firm_land_transaction_relief_withdrawal_tax) is supplied and added. "
        "With those inputs at 0 the tax is as without them. Further returns "
        "on leases at each three-yearly review date, or on assignment or "
        "termination (Sch 19 paras 10 and 11), add the rent tax on the "
        "recalculated net present value (firm_lbtt_lease_review_npv, with "
        "the bands applied to the average of firm_n_lbtt_lease_reviews "
        "leases) less the tax already paid "
        "(firm_lbtt_lease_review_tax_paid); a negative result is a "
        "repayment and reduces the total. The law uses the rates in force at "
        "the lease's effective date; the model uses the year's rates, which "
        "differ only for leases from before 7 February 2020 with a net "
        "present value above £2 million (no 2% band then)."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="The Land and Buildings Transaction Tax (Tax Rates and Tax Bands) (Scotland) Order 2015 Schedule",
            href="https://www.legislation.gov.uk/ssi/2015/126/schedule",
        ),
        dict(
            title="Land and Buildings Transaction Tax (Scotland) Act 2013 Sch 19 para 9",
            href="https://www.legislation.gov.uk/asp/2013/11/schedule/19/paragraph/9",
        ),
        dict(
            title="Land and Buildings Transaction Tax (Scotland) Act 2013 Sch 10 (group relief)",
            href="https://www.legislation.gov.uk/asp/2013/11/schedule/10",
        ),
        dict(
            title="Land and Buildings Transaction Tax (Scotland) Act 2013 Sch 11 (reconstruction and acquisition reliefs)",
            href="https://www.legislation.gov.uk/asp/2013/11/schedule/11",
        ),
        dict(
            title="Land and Buildings Transaction Tax (Scotland) Act 2013 Sch 19 para 10",
            href="https://www.legislation.gov.uk/asp/2013/11/schedule/19/paragraph/10",
        ),
    ]

    def formula(firm, period, parameters):
        lbtt = parameters(period).gov.revenue_scotland.lbtt
        region = firm("firm_region", period)
        in_scotland = region == region.possible_values.SCOTLAND
        tax = firm_transaction_tax(
            firm,
            period,
            lbtt.non_residential.calc,
            lbtt.rent,
            premium_scale=lbtt.non_residential,
            premium_nil_band_rent_limit=lbtt.lease_premium_nil_band_rent_limit,
            acquisition_relief=lambda price, tax: (
                lbtt.acquisition_relief_proportion * tax
            ),
        )
        withdrawal = max_(
            firm("firm_land_transaction_relief_withdrawal_tax", period), 0
        )
        # Further returns on leases at a three-yearly review date, or on
        # assignment or termination (Sch 19 paras 10 and 11): the rent tax on
        # the recalculated net present value less tax already paid, which
        # can be negative (a repayment).
        n_reviews = max_(firm("firm_n_lbtt_lease_reviews", period), 1)
        review_npv = max_(firm("firm_lbtt_lease_review_npv", period), 0)
        review_tax = n_reviews * lbtt.rent.calc(review_npv / n_reviews) - max_(
            firm("firm_lbtt_lease_review_tax_paid", period), 0
        )
        return where(in_scotland, tax + withdrawal + review_tax, 0)
