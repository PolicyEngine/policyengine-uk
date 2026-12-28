from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_corporation_tax_other_charges(Variable):
    value_type = float
    entity = Firm
    label = "Firm corporation tax charges outside the main computation"
    documentation = (
        "Charges the company pays as corporation tax, or as if they were "
        "corporation tax, outside its corporation tax on taxable total "
        "profits: the controlled foreign company charge, tax on loans and "
        "benefits to participators of a close company (CTA 2010 s.455, net "
        "of s.458 relief for repayments, so it can be negative, and "
        "s.464A), corporation tax on restitution interest, corporation tax "
        "at the policyholders' rate, and the three charges on a real estate "
        "investment trust. Each is a rule on supplied amounts and is 0 by "
        "default. Tonnage tax is not here: tonnage tax profits are part of "
        "taxable total profits (firm_tonnage_tax_profits). Repayments of "
        "earlier years' tax are not here either; they are separate "
        "subtractions in firm_tax."
    )
    definition_period = YEAR
    unit = GBP
    adds = [
        "firm_cfc_charge",
        "firm_loans_to_participators_charge",
        "firm_benefits_to_participators_charge",
        "firm_restitution_interest_tax",
        "firm_policyholders_rate_tax",
        "firm_reit_financing_cost_charge",
        "firm_reit_excessive_rights_charge",
        "firm_reit_distribution_shortfall_charge",
    ]
