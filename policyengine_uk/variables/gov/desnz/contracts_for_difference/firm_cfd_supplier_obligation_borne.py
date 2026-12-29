from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.energy_levies import chargeable_mwh, in_northern_ireland


class firm_cfd_supplier_obligation_borne(Variable):
    value_type = float
    entity = Firm
    label = "Contracts for Difference supplier obligation borne by the firm"
    documentation = (
        "The Contracts for Difference supplier obligation in the price of the "
        "electricity the firm buys: its megawatt hours (firm_electricity_kwh) "
        "less its EII exempt share (BICS does not apply: the Exchequer instead "
        "funds a cut in the levy for all customers), times the rate the firm "
        "supplies (firm_cfd_supplier_obligation_rate, pounds per megawatt "
        "hour). The supplier is liable and the firm bears it through its bill. "
        "No rate is published on an official page, so this is an amount "
        "supplied by the firm, not a rate the model computes: it is 0 unless "
        "the rate is supplied. Great Britain only: 0 in Northern Ireland."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2014/2014/contents"

    def formula(firm, period, parameters):
        exemptions = parameters(period).gov.desnz.electricity_levy_exemptions
        eii = exemptions.eii.in_effect.contracts_for_difference
        mwh = chargeable_mwh(firm, period, eii)
        rate = firm("firm_cfd_supplier_obligation_rate", period)
        return where(in_northern_ireland(firm, period), 0, mwh * rate)
