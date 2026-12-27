from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.energy_levies import (
    in_northern_ireland,
    supplied_mwh_after_eii,
)


class firm_supplier_obligation_cfd_operational_costs_levy(Variable):
    value_type = float
    entity = Firm
    label = "Contracts for Difference operational costs levy owed by the firm as a licensed supplier (memo)"
    documentation = (
        "Memo only: the levy owed by a licensed electricity supplier in Great "
        "Britain, the electricity it supplied less EII excluded electricity "
        "(firm_electricity_supplied_to_customers_kwh plus "
        "firm_bics_excluded_electricity_supplied_kwh, since reg. 23(2) does not "
        "deduct BICS electricity) in megawatt hours times "
        "gov.desnz.contracts_for_difference.operational_costs_levy.rate. The "
        "customers who buy the electricity bear the same pounds "
        "(firm_cfd_operational_costs_levy_borne for firms), so this is never a "
        "term of firm_tax, firm_borne_tax or any other total: each pound is "
        "counted once, where it is borne. 0 in Northern Ireland."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2014/2014/regulation/23"

    def formula(firm, period, parameters):
        rate = parameters(
            period
        ).gov.desnz.contracts_for_difference.operational_costs_levy.rate
        supplied = supplied_mwh_after_eii(firm, period)
        return where(in_northern_ireland(firm, period), 0, supplied * rate)
