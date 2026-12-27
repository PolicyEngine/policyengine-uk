from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm
from policyengine_uk.utils.land_transaction_tax import firm_dwelling_transaction_tax


class firm_residential_land_and_buildings_transaction_tax(Variable):
    value_type = float
    entity = Firm
    label = "Land and Buildings Transaction Tax paid by the firm on dwellings"
    documentation = (
        "Land and Buildings Transaction Tax the firm pays as buyer of dwellings "
        "in Scotland: the residential bands by slice, plus the Additional "
        "Dwelling Supplement on the whole price of a purchase of £40,000 or "
        "more. The supplement applies to any buyer that is not an individual, "
        "on the first dwelling too (Sch 2A para 3). The bands apply to the "
        "average of firm_n_residential_purchases purchases. That lowers the tax "
        "where the purchases fall in different bands, and gives 0 where the "
        "average is below £40,000 even if some purchases are not. It raises the "
        "tax only where some purchases are below £40,000 and the average is "
        "not. Sole traders pay 0: they are individuals, taxed through the "
        "household inputs. The rates are shared with households, so a reform to "
        "them moves both. Modelled from 2016-17; earlier years give 0. Rates "
        "are read at 30 April and apply to the whole year, so the supplement "
        "misses its rises from 25 January 2019, 16 December 2022 and 5 December "
        "2024, and 2020-21 misses the temporary nil rate band from 15 July "
        "2020. Rent on residential leases is exempt. Not modelled: the "
        "supplement on the dwellings in a purchase of mixed property (Sch 2A "
        "para 4(3)(b)), the floor under multiple dwellings relief, that relief "
        "on six or more dwellings, which pays far less than the non-residential "
        "rates charged here, contracts protected from a rate rise, and "
        "purchases by partnerships of individuals."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="The Land and Buildings Transaction Tax (Tax Rates and Tax Bands) (Scotland) Order 2015 Schedule",
            href="https://www.legislation.gov.uk/ssi/2015/126/schedule",
        ),
        dict(
            title="Land and Buildings Transaction Tax (Scotland) Act 2013 Sch 2A para 3",
            href="https://www.legislation.gov.uk/asp/2013/11/schedule/2A/paragraph/3",
        ),
        dict(
            title="Land and Buildings Transaction Tax (Scotland) Act 2013 Sch 2A para 4",
            href="https://www.legislation.gov.uk/asp/2013/11/schedule/2A/paragraph/4",
        ),
    ]

    def formula_2016(firm, period, parameters):
        residential = parameters(period).gov.revenue_scotland.lbtt.residential
        region = firm("firm_region", period)
        in_scotland = region == region.possible_values.SCOTLAND

        def purchase_tax(price):
            supplement = where(
                price >= residential.additional_residence_minimum,
                residential.additional_residence_surcharge * price,
                0,
            )
            return residential.rate.calc(price) + supplement

        tax = firm_dwelling_transaction_tax(firm, period, purchase_tax)
        return where(in_scotland, tax, 0)
