from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.energy_levies import chargeable_mwh, in_northern_ireland


class firm_nuclear_rab_supplier_obligation_borne(Variable):
    value_type = float
    entity = Firm
    label = "Nuclear regulated asset base supplier obligation borne by the firm"
    documentation = (
        "The nuclear regulated asset base (Sizewell C) supplier obligation in "
        "the price of the electricity the firm buys: its megawatt hours "
        "(firm_electricity_kwh) less its EII exempt share, times the rate the "
        "firm supplies (firm_nuclear_rab_supplier_obligation_rate, pounds per "
        "megawatt hour), where gov.desnz.nuclear_rab.supplier_obligation.in_force "
        "is true: from 2025-26, as the first charging year began on 4 November "
        "2025. In earlier years it is 0 whatever rate is supplied; to charge it "
        "earlier, reform that parameter. For 2025-26 supply the average rate "
        "over the whole year. The supplier is liable and the firm bears it "
        "through its bill. No rate is published on an official page, so this is "
        "an amount supplied by the firm, not a rate the model computes: it is 0 "
        "unless the rate is supplied. Great Britain only: 0 in Northern Ireland."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2023/254/contents",
        "https://www.ofgem.gov.uk/transparency-document/allowed-revenue-sizewell-c-first-charging-year",
    )

    def formula(firm, period, parameters):
        gov = parameters(period).gov.desnz
        eii = gov.electricity_levy_exemptions.eii.in_effect.nuclear_rab
        mwh = chargeable_mwh(firm, period, eii)
        rate = firm("firm_nuclear_rab_supplier_obligation_rate", period)
        charge = mwh * rate * gov.nuclear_rab.supplier_obligation.in_force
        return where(in_northern_ireland(firm, period), 0, charge)
