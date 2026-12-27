from policyengine_uk.model_api import *


class firm_owners(Variable):
    value_type = int
    entity = Firm
    label = "Owners of an unincorporated firm"
    documentation = (
        "The people who are taxed on the firm's profit as their own trading "
        "income: one for a sole trader, firm_partners (at least 1) for a "
        "partnership, and none for a company or another legal form."
    )
    definition_period = YEAR

    def formula(firm, period, parameters):
        legal_form = firm("firm_legal_form", period)
        forms = legal_form.possible_values
        partners = max_(firm("firm_partners", period), 1)
        return select(
            [legal_form == forms.SOLE_TRADER, legal_form == forms.PARTNERSHIP],
            [1, partners],
            default=0,
        )
