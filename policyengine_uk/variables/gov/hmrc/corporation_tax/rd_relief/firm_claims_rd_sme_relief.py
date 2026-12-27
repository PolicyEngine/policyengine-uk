from policyengine_uk.model_api import *


class firm_claims_rd_sme_relief(Variable):
    value_type = bool
    entity = Firm
    label = "Firm claims SME R&D relief"
    documentation = (
        "Whether the firm claims R&D relief under Chapter 2 of Part 13 of the "
        "Corporation Tax Act 2009 rather than the R&D expenditure credit. "
        "Before April 2024 every SME company with qualifying expenditure did. "
        "From April 2024 only an SME company that is R&D intensive, or in the "
        "grace period after a year when it was, and makes a "
        "trading loss before the additional deduction (enhanced R&D intensive "
        "support) does. The trading loss is trading profit less capital "
        "allowances, plus any Audio-Visual or Video Games Expenditure "
        "Credit, or supplied ring fence profits (firm_rd_trade_profit)."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1044",
        "https://www.gov.uk/hmrc-internal-manuals/corporate-intangibles-research-and-development-manual/cird121000",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.corporation_tax.rd_relief
        other_conditions = firm("firm_meets_rd_sme_relief_other_conditions", period)
        if not p.merged_scheme_in_effect:
            return other_conditions
        return other_conditions & firm("firm_is_rd_intensive", period)
