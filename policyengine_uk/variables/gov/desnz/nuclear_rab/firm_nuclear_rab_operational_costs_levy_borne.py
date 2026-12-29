from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.energy_levies import chargeable_mwh, in_northern_ireland


class firm_nuclear_rab_operational_costs_levy_borne(Variable):
    value_type = float
    entity = Firm
    label = "Nuclear regulated asset base operational costs levy borne by the firm"
    documentation = (
        "The nuclear regulated asset base operational costs levy in the price "
        "of the electricity the firm buys: its megawatt hours "
        "(firm_electricity_kwh) less its EII exempt share, times "
        "gov.desnz.nuclear_rab.operational_costs_levy.rate (SI 2023/254 reg. "
        "23). The supplier is liable and the firm bears it through its bill. "
        "Great Britain only: 0 in Northern Ireland. The model starts in "
        "2026-27, the first whole year of collection."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2023/254/regulation/23",
        "https://www.legislation.gov.uk/uksi/2026/359/made",
    )

    def formula(firm, period, parameters):
        gov = parameters(period).gov.desnz
        eii = gov.electricity_levy_exemptions.eii.in_effect.nuclear_rab
        mwh = chargeable_mwh(firm, period, eii)
        return where(
            in_northern_ireland(firm, period),
            0,
            mwh * gov.nuclear_rab.operational_costs_levy.rate,
        )
