from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.energy_levies import chargeable_mwh, in_northern_ireland


class firm_capacity_market_charge_borne(Variable):
    value_type = float
    entity = Firm
    label = "Capacity Market supplier charge borne by the firm"
    documentation = (
        "The Capacity Market supplier charge in the price of the electricity "
        "the firm buys: its megawatt hours (firm_electricity_kwh) less its EII "
        "exempt share from 2024-25 and its BICS exempt share from 2027-28, "
        "times the rate the firm supplies (firm_capacity_market_charge_rate, "
        "pounds per megawatt hour). The supplier is liable and the firm bears "
        "it through its bill. No rate is published on an official page, so this "
        "is an amount supplied by the firm, not a rate the model computes: it "
        "is 0 unless the rate is supplied. Great Britain only: 0 in Northern "
        "Ireland."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2014/3354/regulation/6",
        "https://www.legislation.gov.uk/uksi/2026/1171/regulation/8/made",
    )

    def formula(firm, period, parameters):
        exemptions = parameters(period).gov.desnz.electricity_levy_exemptions
        eii = exemptions.eii.in_effect.capacity_market
        bics = exemptions.bics.in_effect.capacity_market
        mwh = chargeable_mwh(firm, period, eii, bics)
        rate = firm("firm_capacity_market_charge_rate", period)
        return where(in_northern_ireland(firm, period), 0, mwh * rate)
