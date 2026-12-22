from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_residential_flat_rate_relief(Variable):
    value_type = float
    entity = Firm
    label = "Memo: Stamp Duty Land Tax relief from the company flat rate on dwellings"
    documentation = (
        "A memo line, in no total and not support: the relief is already "
        "netted in firm_residential_stamp_duty_land_tax, because relieved "
        "dwellings are supplied in firm_residential_consideration and pay "
        "the ordinary rates there. It is the flat rate "
        "(gov.hmrc.stamp_duty.residential.purchase.company_flat_rate) on "
        "firm_residential_flat_rate_relieved_consideration less the ordinary "
        "tax on it for a buyer that is not an individual (the higher rates "
        "for additional dwellings), with the bands applied to the average of "
        "firm_n_residential_flat_rate_relieved_purchases purchases, floored "
        "at 0 (Finance Act 2003 Sch 4A paras 3 and 5 to 5FA). The "
        "non-resident surcharge applies to both charges, so it cancels. "
        "Zero where firm_residential_stamp_duty_land_tax does not apply: "
        "in Scotland, in Wales from April 2018 (when Land Transaction Tax "
        "replaced SDLT), for a sole trader, or when gov.hmrc.stamp_duty.abolish is set. "
        "Modelled from 2016-17, as the tax is. HMRC's estimate of the "
        "relief is £45 million in 2025-26."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Finance Act 2003 Sch 4A",
            href="https://www.legislation.gov.uk/ukpga/2003/14/schedule/4A",
        ),
        dict(
            title="Finance Act 2003 Sch 4ZA",
            href="https://www.legislation.gov.uk/ukpga/2003/14/schedule/4ZA",
        ),
    ]

    def formula_2016(firm, period, parameters):
        stamp_duty = parameters(period).gov.hmrc.stamp_duty
        purchase = stamp_duty.residential.purchase
        additional = purchase.additional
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
        legal_form = firm("firm_legal_form", period)
        is_sole_trader = legal_form == legal_form.possible_values.SOLE_TRADER
        liable = (
            (in_england_or_northern_ireland | (in_wales & stamp_duty.applies_in_wales))
            & ~is_sole_trader
            & (not stamp_duty.abolish)
        )
        n = max_(firm("firm_n_residential_flat_rate_relieved_purchases", period), 1)
        price = (
            max_(firm("firm_residential_flat_rate_relieved_consideration", period), 0)
            / n
        )
        ordinary_tax = where(
            additional.higher_rates_apply & (price >= additional.min),
            additional.rate.calc(price),
            purchase.main.subsequent.calc(price),
        )
        relief = n * max_(purchase.company_flat_rate * price - ordinary_tax, 0)
        return where(liable, relief, 0)
