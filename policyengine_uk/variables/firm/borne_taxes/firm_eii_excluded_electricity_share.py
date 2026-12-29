from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_eii_excluded_electricity_share(Variable):
    value_type = float
    entity = Firm
    label = "Share of the firm's electricity on an EII certificate"
    documentation = (
        "Share of firm_electricity_kwh supplied through meters covered by an "
        "energy-intensive industries certificate and used in the eligible "
        "(specified) activity, before the exempt proportion: not the "
        "certificate's figure, which already applies it and is rounded to the "
        "nearest hundredth (Electricity Supplier "
        "Obligations (Amendment & Excluded Electricity) Regulations 2015 regs. "
        "6 and 11). That share, times "
        "gov.desnz.electricity_levy_exemptions.eii.exempt_proportion (85%, 100% "
        "from 1 April 2024) and rounded in the same way, is excluded from the Great Britain levies for "
        "which the exemption is in effect. It applies in Great Britain only. "
        "Defaults to 0; values are clipped to 0 to 1."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "/1"
    reference = "https://www.legislation.gov.uk/uksi/2015/721/regulation/11"
