from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_meets_rd_sme_relief_other_conditions(Variable):
    value_type = bool
    entity = Firm
    label = "Firm meets the conditions for SME R&D relief other than intensity"
    documentation = (
        "Whether the firm is an SME company with qualifying R&D expenditure "
        "and, from April 2024, makes a trading loss before the additional "
        "deduction: the conditions for relief under Chapter 2 of Part 13 of "
        "the Corporation Tax Act 2009 apart from R&D intensity. The trading "
        "loss is trading profit less capital allowances, plus any "
        "Audio-Visual or Video Games Expenditure Credit, or supplied ring "
        "fence profits (firm_rd_trade_profit)."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/ukpga/2009/4/section/1044"

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.corporation_tax.rd_relief
        legal_form = firm("firm_legal_form", period)
        sme_with_rd = (
            (legal_form == legal_form.possible_values.COMPANY)
            & firm("firm_is_sme", period)
            & (firm("firm_qualifying_rd_expenditure", period) > 0)
        )
        if not p.merged_scheme_in_effect:
            return sme_with_rd
        return sme_with_rd & (firm("firm_rd_trade_profit", period) < 0)
