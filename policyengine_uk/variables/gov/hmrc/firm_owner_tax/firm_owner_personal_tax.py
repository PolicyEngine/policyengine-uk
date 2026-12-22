from policyengine_uk.model_api import *


class firm_owner_personal_tax(Variable):
    value_type = float
    entity = Firm
    label = (
        "Income tax and NICs on the owners' trading profit, if this profit "
        "were the owner's only income"
    )
    documentation = (
        "Illustrative. Income tax, Class 4 and Class 2 on a sole trader's or "
        "partnership's profit, each owner's share taxed as their only income. "
        "The household side, where the owner's self_employment_income bears "
        "these taxes, is the source of truth, so this total is never part of "
        "firm_tax, firm_only_tax, firm_tax_change_total or firm_tax_incidence. "
        "A partnership left at the default of 1 partner gives an upper bound. "
        "0 for a company or another legal form."
    )
    definition_period = YEAR
    unit = GBP
    adds = [
        "firm_owner_income_tax",
        "firm_owner_class_4_ni",
        "firm_owner_class_2_ni",
    ]
