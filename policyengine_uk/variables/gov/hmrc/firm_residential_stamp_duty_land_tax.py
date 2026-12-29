from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm
from policyengine_uk.utils.land_transaction_tax import firm_dwelling_transaction_tax


class firm_residential_stamp_duty_land_tax(Variable):
    value_type = float
    entity = Firm
    label = "Stamp Duty Land Tax paid by the firm on dwellings"
    documentation = (
        "Stamp Duty Land Tax the firm pays as purchaser (Finance Act 2003 s.85) "
        "on dwellings in England and Northern Ireland, and in Wales while "
        "gov.hmrc.stamp_duty.applies_in_wales holds. A buyer that is not an "
        "individual pays the higher rates for additional dwellings on any "
        "purchase of £40,000 or more, the first included (Sch 4ZA paras 4 and "
        "7), and the main rates below that. The bands apply to the average of "
        "firm_n_residential_purchases purchases. That lowers the tax where the "
        "purchases fall in different bands, and gives 0 where the average is "
        "below £40,000 even if some purchases are not. It raises the tax only "
        "where some purchases are below £40,000 and the average is not. "
        "Dwellings in firm_residential_flat_rate_consideration pay "
        "gov.hmrc.stamp_duty.residential.purchase.company_flat_rate on the "
        "whole price (Sch 4A). A non-resident firm "
        "(firm_is_non_resident_dwelling_buyer) pays the surcharge on both "
        "(s.75ZA). Sole traders pay 0: they are individuals, taxed through the "
        "household inputs. The higher rates are shared with households' "
        "purchases of additional dwellings, so a reform to them moves both. "
        "Zero when a reform sets gov.hmrc.stamp_duty.abolish. The household "
        "corporate_sdlt spreads HMRC's residential receipts from non-natural "
        "persons over households; a reform should move this or that, not both. "
        "Modelled from 2016-17; earlier years give 0. Rates are read at 30 "
        "April and apply to the whole year, so 2020-21 misses the temporary "
        "bands from 8 July 2020, 2021-22 keeps them all year, 2022-23 misses "
        "the bands from 23 September 2022, and 2024-25 misses the two-point "
        "rises from 31 October 2024. Not modelled: rent on residential leases, "
        "the 1% floor under multiple dwellings relief, that relief on six or "
        "more dwellings (repealed from 1 June 2024), contracts protected from a "
        "rate rise, and purchases by partnerships of individuals. The annual "
        "tax on enveloped dwellings is firm_annual_tax_on_enveloped_dwellings."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Finance Act 2003 s.85",
            href="https://www.legislation.gov.uk/ukpga/2003/14/section/85",
        ),
        dict(
            title="Finance Act 2003 Sch 4ZA",
            href="https://www.legislation.gov.uk/ukpga/2003/14/schedule/4ZA",
        ),
        dict(
            title="Finance Act 2003 Sch 4A para 3",
            href="https://www.legislation.gov.uk/ukpga/2003/14/schedule/4A/paragraph/3",
        ),
        dict(
            title="Finance Act 2003 s.75ZA",
            href="https://www.legislation.gov.uk/ukpga/2003/14/section/75ZA",
        ),
    ]

    def formula_2016(firm, period, parameters):
        stamp_duty = parameters(period).gov.hmrc.stamp_duty
        purchase = stamp_duty.residential.purchase
        additional = purchase.additional
        surcharge = stamp_duty.residential.non_resident_surcharge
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
        surcharge_rate = where(
            firm("firm_is_non_resident_dwelling_buyer", period), surcharge.rate, 0
        )

        def ordinary_purchase_tax(price):
            pays_higher_rates = additional.higher_rates_apply & (
                price >= additional.min
            )
            return where(
                pays_higher_rates,
                additional.rate.calc(price),
                purchase.main.subsequent.calc(price),
            ) + where(price >= surcharge.min, surcharge_rate * price, 0)

        tax = firm_dwelling_transaction_tax(
            firm,
            period,
            ordinary_purchase_tax,
            flat_rate=purchase.company_flat_rate + surcharge_rate,
        )
        return where(liable, tax, 0)
