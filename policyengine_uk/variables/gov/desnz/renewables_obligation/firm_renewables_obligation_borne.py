from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.energy_levies import (
    chargeable_mwh,
    electricity_mwh,
    in_northern_ireland,
    in_scotland,
)


class firm_renewables_obligation_borne(Variable):
    value_type = float
    entity = Firm
    label = "Renewables Obligation borne by the firm"
    documentation = (
        "The Renewables Obligation in the price of the electricity the firm "
        "buys: its megawatt hours (firm_electricity_kwh) times the obligation "
        "level for its nation (Renewables Obligation Certificates per megawatt "
        "hour) times the buy-out price per certificate. The supplier is liable "
        "(Renewables Obligation Order 2015 art. 7; Renewables Obligation Order "
        "(Northern Ireland) 2009 art. 5) and meets most of it with "
        "certificates bought from generators rather than cash; level times "
        "buy-out price is the cost per megawatt hour the government itself "
        "uses. In Great Britain the firm's EII exempt share is left out from "
        "2018-19 (2017-18 and earlier charge it in full, as the exemption had "
        "not started), and its BICS exempt share from 2027-28 (in Scotland under "
        "its own order, SSI 2026/338). Northern Ireland has its "
        "own level and no exemptions. The Exchequer's payment of 75% of "
        "domestic Renewables Obligation costs from 1 April 2026 is read "
        "here as not reaching non-domestic supply. The model starts in 2015-16; 2027-28 "
        "uses the 2026-27 buy-out price, carried forward until Ofgem "
        "publishes the 2027-28 price."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2015/1947/article/7",
        "https://www.legislation.gov.uk/nisr/2009/154/article/5",
        "https://www.ofgem.gov.uk/data/renewables-obligation-buy-out-price-and-mutualisation-threshold-and-ceilings-2026-2027",
    )

    def formula(firm, period, parameters):
        gov = parameters(period).gov.desnz
        ro = gov.renewables_obligation
        exemptions = gov.electricity_levy_exemptions
        bics = exemptions.bics.in_effect
        ni = in_northern_ireland(firm, period)
        bics_applies = where(
            in_scotland(firm, period),
            bics.renewables_obligation_scotland,
            bics.renewables_obligation_england_and_wales,
        )
        great_britain = chargeable_mwh(
            firm,
            period,
            exemptions.eii.in_effect.renewables_obligation,
            bics_applies,
        )
        mwh = where(ni, electricity_mwh(firm, period), great_britain)
        level = where(
            ni,
            ro.obligation_level.northern_ireland,
            ro.obligation_level.great_britain,
        )
        return mwh * level * ro.buy_out_price
