from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_eii_support_levy_rate(Variable):
    value_type = float
    entity = Firm
    label = "EII Support Levy rate on the firm's bill"
    documentation = (
        "Pounds per megawatt hour that the firm bears for the EII Support Levy, "
        "which funds the Network Charging Compensation scheme through its "
        "electricity bill. Elexon shares each month's estimated levy fund by "
        "suppliers' electricity supplied, 12 months in arrears (Energy- "
        "Intensive Industry Electricity Support Payments and Levy Regulations "
        "2024 reg. 18); there is no rate in law. So the model holds the shape "
        "of the charge and the firm supplies the rate: it is an amount "
        "supplied, not a rate the model computes. It is charged on "
        "firm_electricity_kwh less any exempt share, and only from "
        "2025-26: the levy was not payable before April 2025, so a rate supplied "
        "for an earlier year charges nothing unless a reform sets "
        "gov.desnz.eii_support_levy.in_force to true. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2024/409/regulation/18"
