from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_visitor_levy_scotland_deduction_rate(Variable):
    value_type = float
    entity = Firm
    label = "Share of Scottish visitor levy the provider may keep"
    documentation = (
        "Share of the levy payable that the council's scheme lets the provider "
        "deduct and keep for its administrative costs (permitted deduction, "
        "Visitor Levy (Scotland) Act 2024 s12A, from 21 July 2026), for "
        "councils other than Edinburgh and West Dunbartonshire, as a fraction "
        "(0.015 where the provider keeps 1.5%). Clipped to 0 to 1. Defaults to "
        "0."
    )
    definition_period = YEAR
    unit = "/1"
    default_value = 0
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/asp/2024/8/section/12A",
        "https://www.west-dunbarton.gov.uk/business/visitor-levy/west-dunbartonshire-visitor-levy-scheme",
    )
