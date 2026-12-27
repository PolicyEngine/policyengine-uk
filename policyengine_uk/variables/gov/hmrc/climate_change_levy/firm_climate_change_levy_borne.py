from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_climate_change_levy_borne(Variable):
    value_type = float
    entity = Firm
    label = "Climate change levy borne by the firm"
    documentation = (
        "Climate change levy in the price of the energy the firm buys: its "
        "electricity and gas kilowatt hours, and its LPG and other taxable "
        "commodity kilograms, at the main rates (Finance Act 2000 Sch. 6 "
        "para. 42(1)(a)), or, for a firm with a climate change agreement, at "
        "the reduced-rate percentages of them (para. 42(1)(ba) to (c)). The "
        "supplier is liable (para. 40) and the firm bears the levy through its "
        "bill, so this is not in firm_tax or firm_only_tax: it is a term of "
        "firm_borne_tax. The supplier's liability is not modelled as well. "
        "Rates change on 1 April and are read at 30 April, so the rates from 1 "
        "April apply to the whole year. Not modelled: the exemptions and the "
        "half-rate supplies before 1 November 2007 and the scrap metal "
        "recycling rate in 2013-14, and gas burned in Northern Ireland, which was exempt "
        "to 31 March 2011 and had its own lower rate to 31 October 2013: the "
        "model applies the main gas rate. Carbon price support on fuel used "
        "to generate electricity is carbon_price_support. Negative inputs "
        "count as 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2000/17/schedule/6/paragraph/40",
        "https://www.legislation.gov.uk/ukpga/2000/17/schedule/6/paragraph/42",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.climate_change_levy
        cca = firm("firm_has_climate_change_agreement", period)
        main = p.rate
        reduced = p.reduced_rate
        quantities_and_rates = [
            ("firm_ccl_electricity_kwh", main.electricity, reduced.electricity),
            ("firm_ccl_gas_kwh", main.gas, reduced.gas),
            ("firm_ccl_lpg_kg", main.lpg, reduced.lpg),
            ("firm_ccl_other_kg", main.other, reduced.other),
        ]
        levy = 0
        for variable, rate, reduced_share in quantities_and_rates:
            quantity = max_(firm(variable, period), 0)
            levy = levy + quantity * rate * where(cca, reduced_share, 1)
        return levy
