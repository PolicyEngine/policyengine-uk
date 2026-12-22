from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_network_charging_compensation_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Network Charging Compensation received by the firm"
    documentation = (
        "Network Charging Compensation for energy-intensive industries "
        "(British Industry Supercharger). It is paid from the EII Support "
        "Levy on electricity suppliers, so it is levy-funded support, not "
        "Exchequer money. Formula: where the firm holds an EII Exemption "
        "Scheme certificate (firm_eii_certificate_holder), "
        "gov.desnz.network_charging_compensation.rate times its eligible "
        "network charges (firm_eii_eligible_network_charges, floored at 0). "
        "The rate is 60% from 1 April 2024 and 90% from 1 April 2026. The "
        "rule is on an accrual basis: it gives the compensation for charges "
        "incurred in the year. Payments arrive about 12 months in arrears, "
        "so cash at 90% reaches firms from 2027-28; that timing is not "
        "modelled. Also not modelled: the claim process and any scheme "
        "budget limit. The receipt is not netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2024/409/regulation/13",
        "https://www.legislation.gov.uk/uksi/2026/243/made",
    )

    def formula(firm, period, parameters):
        rate = parameters(period).gov.desnz.network_charging_compensation.rate
        holder = firm("firm_eii_certificate_holder", period)
        charges = max_(firm("firm_eii_eligible_network_charges", period), 0)
        return where(holder, rate * charges, 0)
