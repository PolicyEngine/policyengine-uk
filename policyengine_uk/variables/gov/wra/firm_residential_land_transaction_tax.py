from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm
from policyengine_uk.utils.land_transaction_tax import firm_dwelling_transaction_tax


class firm_residential_land_transaction_tax(Variable):
    value_type = float
    entity = Firm
    label = "Land Transaction Tax paid by the firm on dwellings"
    documentation = (
        "Land Transaction Tax the firm pays as buyer of dwellings in Wales, "
        "once gov.hmrc.stamp_duty.applies_in_wales no longer holds. A buyer "
        "that is not an individual pays the higher residential rates on any "
        "purchase of £40,000 or more, the first included (Sch 5 paras 20 and "
        "21), and the main rates below that. The bands apply to the average of "
        "firm_n_residential_purchases purchases. That lowers the tax where the "
        "purchases fall in different bands, and gives 0 where the average is "
        "below £40,000 even if some purchases are not. It raises the tax only "
        "where some purchases are below £40,000 and the average is not. Sole "
        "traders pay 0: they are individuals, taxed through the household "
        "inputs. The rates are shared with households, so a reform to them "
        "moves both. Modelled from 2018-19, when the tax began; earlier years "
        "give 0. Rates are read at 30 April and apply to the whole year, so the "
        "one-point rises from 22 December 2020 and 11 December 2024 count from "
        "the next year. Rent on residential leases is exempt. Not modelled: "
        "contracts protected from a rate rise, purchases by partnerships "
        "of individuals, and the exception for homes costing £400,000 or less "
        "that are let to a local authority (Sch 5 para 20A, from 13 February "
        "2026). With multiple dwellings relief (Sch 13), enter each dwelling "
        "as a purchase, six or more in one deal included: Sch 13 para 6 "
        "charges the higher rates on the average price. Its floor, 3% of the "
        "price from 13 February 2026 and 1% before, is below the lowest "
        "higher rate in every year, so it does not raise the tax where the "
        "average is £40,000 or more; below that it is not modelled."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="The Land Transaction Tax (Tax Bands and Tax Rates) (Wales) Regulations 2018 Schedule",
            href="https://www.legislation.gov.uk/wsi/2018/128/schedule",
        ),
        dict(
            title="Land Transaction Tax and Anti-avoidance of Devolved Taxes (Wales) Act 2017 Sch 5 para 20",
            href="https://www.legislation.gov.uk/anaw/2017/1/schedule/5/paragraph/20",
        ),
        dict(
            title="Land Transaction Tax and Anti-avoidance of Devolved Taxes (Wales) Act 2017 Sch 13 para 6 (multiple dwellings relief)",
            href="https://www.legislation.gov.uk/anaw/2017/1/schedule/13/paragraph/6",
        ),
    ]

    def formula_2018(firm, period, parameters):
        p = parameters(period).gov
        residential = p.wra.land_transaction_tax.residential
        region = firm("firm_region", period)
        in_wales = region == region.possible_values.WALES
        liable = in_wales & (not p.hmrc.stamp_duty.applies_in_wales)

        def purchase_tax(price):
            return where(
                price >= residential.higher_rate_minimum,
                residential.higher_rate.calc(price),
                residential.primary.calc(price),
            )

        tax = firm_dwelling_transaction_tax(firm, period, purchase_tax)
        return where(liable, tax, 0)
