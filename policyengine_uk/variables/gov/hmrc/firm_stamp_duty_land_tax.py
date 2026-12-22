from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm
from policyengine_uk.utils.land_transaction_tax import (
    firm_transaction_tax,
    purchase_tax,
)


class firm_stamp_duty_land_tax(Variable):
    value_type = float
    entity = Firm
    label = "Stamp Duty Land Tax paid by the firm on non-residential land"
    documentation = (
        "Stamp Duty Land Tax the firm pays as purchaser (Finance Act 2003 "
        "s.85) on non-residential land in England and Northern Ireland, and "
        "in Wales while gov.hmrc.stamp_duty.applies_in_wales holds. The "
        "consideration other than rent (firm_non_residential_consideration) "
        "is charged with Table B of s.55, on the whole price or by slice as "
        "gov.hmrc.stamp_duty.non_residential.purchase_charged_on_whole_price "
        "sets, and the net present value of lease rent "
        "(firm_non_residential_lease_npv) with Table B of Sch 5 para 2(3); "
        "the two are added. The rent does not change the tax on a premium: "
        "the rule taking the 0% band from a premium where the relevant rent "
        "was at least £1,000 (Sch 5 para 9A) was omitted for effective "
        "dates from 17 March 2016 (Finance Act 2016 s.127(11)-(12)), and it "
        "and the earlier para 9(2) rule are not modelled for years before. "
        "The bands apply to the average of "
        "firm_n_non_residential_purchases transactions. Zero when a reform "
        "sets gov.hmrc.stamp_duty.abolish. The household corporate_sdlt "
        "spreads HMRC's non-residential receipts from non-natural persons "
        "over households; a reform should move this or that, not both. "
        "Reliefs: transactions exempt under group or reconstruction relief "
        "(Sch 7 paras 1 and 7; firm_group_relief_consideration, "
        "firm_group_relief_lease_npv, firm_n_group_relief_transactions) pay "
        "nothing, and the other transactions share the rest of the totals. "
        "Transactions with acquisition relief (para 8; "
        "firm_acquisition_relief_consideration, "
        "firm_n_acquisition_relief_transactions) pay the lower of the tax and "
        "gov.hmrc.stamp_duty.acquisition_relief_rate of their consideration. "
        "Tax on the withdrawal of those reliefs "
        "(firm_land_transaction_relief_withdrawal_tax) is supplied and added. "
        "With those inputs at 0 the tax is as without them."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Finance Act 2003 s.55",
            href="https://www.legislation.gov.uk/ukpga/2003/14/section/55",
        ),
        dict(
            title="Finance Act 2003 s.85",
            href="https://www.legislation.gov.uk/ukpga/2003/14/section/85",
        ),
        dict(
            title="Finance Act 2003 Sch 5 para 2",
            href="https://www.legislation.gov.uk/ukpga/2003/14/schedule/5/paragraph/2",
        ),
        dict(
            title="Finance Act 2003 Sch 7 (group, reconstruction and acquisition reliefs)",
            href="https://www.legislation.gov.uk/ukpga/2003/14/schedule/7",
        ),
    ]

    def formula(firm, period, parameters):
        stamp_duty = parameters(period).gov.hmrc.stamp_duty
        non_residential = stamp_duty.non_residential
        region = firm("firm_region", period)
        regions = region.possible_values
        in_england_or_northern_ireland = np.isin(
            region.decode_to_str(),
            [
                regions.NORTH_EAST.name,
                regions.NORTH_WEST.name,
                regions.YORKSHIRE.name,
                regions.EAST_MIDLANDS.name,
                regions.WEST_MIDLANDS.name,
                regions.EAST_OF_ENGLAND.name,
                regions.LONDON.name,
                regions.SOUTH_EAST.name,
                regions.SOUTH_WEST.name,
                regions.NORTHERN_IRELAND.name,
            ],
        )
        in_wales = region == regions.WALES
        liable = (
            in_england_or_northern_ireland | (in_wales & stamp_duty.applies_in_wales)
        ) & (not stamp_duty.abolish)
        tax = firm_transaction_tax(
            firm,
            period,
            lambda price: purchase_tax(
                non_residential.purchase,
                price,
                non_residential.purchase_charged_on_whole_price,
            ),
            non_residential.rent,
            acquisition_relief=lambda price, tax: min_(
                tax, stamp_duty.acquisition_relief_rate * price
            ),
        )
        withdrawal = max_(
            firm("firm_land_transaction_relief_withdrawal_tax", period), 0
        )
        return where(liable, tax + withdrawal, 0)
