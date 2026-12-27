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
        "megawatt hour). The supplier is liable and the firm bears it through "
        "its bill. No rate is published on an official page, so this is an "
        "amount supplied by the firm, not a rate the model computes: it is 0 "
        "unless the rate is supplied. The supplied rate is charged in any year: "
        "the first charging year was not verified, so nothing stops a rate "
        "supplied for a year before the charge began. Great Britain only: 0 in Northern "
        "Ireland."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2023/254/contents"

    def formula(firm, period, parameters):
        exemptions = parameters(period).gov.desnz.electricity_levy_exemptions
        eii = exemptions.eii.in_effect.nuclear_rab
        mwh = chargeable_mwh(firm, period, eii)
        rate = firm("firm_nuclear_rab_supplier_obligation_rate", period)
        return where(in_northern_ireland(firm, period), 0, mwh * rate)
