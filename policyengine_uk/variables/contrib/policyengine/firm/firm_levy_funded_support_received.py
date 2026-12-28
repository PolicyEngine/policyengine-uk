from policyengine_uk.model_api import *


class firm_levy_funded_support_received(Variable):
    label = "Support the firm receives from levy-funded schemes"
    documentation = (
        "Payments to the firm from schemes funded by a levy on firms or on "
        "energy bills rather than by the Exchequer: Renewables Obligation "
        "certificates, Feed-in Tariffs, Contracts for Difference, the "
        "Capacity Market, Green Gas Support, Network Charging "
        "Compensation, nuclear regulated asset base payments, and CITB and "
        "ECITB training grants. A scheme with mixed funding is classed by its form, so "
        "the Renewables Obligation is levy-funded. The levies themselves are "
        "counted where they are borne, in firm_borne_tax or the supplier "
        "memos; this total is the receiving side and is never netted off "
        "them. It is not a term of gov_spending. To add a scheme, add its "
        "variable to the list."
    )
    entity = Firm
    definition_period = YEAR
    value_type = float
    unit = GBP
    adds = [
        "firm_capacity_market_receipt",
        "firm_citb_grant_receipt",
        "firm_contracts_for_difference_receipt",
        "firm_ecitb_grant_receipt",
        "firm_feed_in_tariff_receipt",
        "firm_green_gas_support_scheme_receipt",
        "firm_low_carbon_business_model_receipt",
        "firm_network_charging_compensation_receipt",
        "firm_ni_renewables_obligation_receipt",
        "firm_renewables_obligation_receipt",
    ]
