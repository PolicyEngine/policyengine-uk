from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.energy_levies import chargeable_mwh, in_northern_ireland


class firm_eii_support_levy_borne(Variable):
    value_type = float
    entity = Firm
    label = "EII Support Levy borne by the firm"
    documentation = (
        "The EII Support Levy, which funds the Network Charging Compensation "
        "scheme in the price of the electricity the firm buys: its megawatt "
        "hours (firm_electricity_kwh) less its EII exempt share, "
        "times the rate the firm supplies (firm_eii_support_levy_rate, pounds "
        "per megawatt hour), where gov.desnz.eii_support_levy.in_force is true: "
        "from 2025-26, as suppliers first paid in April 2025, a year after the "
        "first claim month (SI 2024/409 reg. 4). In earlier years it is 0 "
        "whatever rate is supplied; to charge it earlier, reform that "
        "parameter. The supplier is liable and the firm bears it "
        "through its bill. No rate is published on an official page, so this is "
        "an amount supplied by the firm, not a rate the model computes: it is 0 "
        "unless the rate is supplied. Great Britain only: 0 in Northern "
        "Ireland."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2024/409/regulation/4",
        "https://www.legislation.gov.uk/uksi/2024/409/regulation/18",
    )

    def formula(firm, period, parameters):
        gov = parameters(period).gov.desnz
        eii = gov.electricity_levy_exemptions.eii.in_effect.eii_support_levy
        mwh = chargeable_mwh(firm, period, eii)
        rate = firm("firm_eii_support_levy_rate", period)
        levy = mwh * rate * gov.eii_support_levy.in_force
        return where(in_northern_ireland(firm, period), 0, levy)
