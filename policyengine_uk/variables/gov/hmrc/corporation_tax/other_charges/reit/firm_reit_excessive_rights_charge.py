from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_reit_excessive_rights_charge(Variable):
    value_type = float
    entity = Firm
    label = "Firm UK REIT charge on distributions to holders of excessive rights"
    documentation = (
        "Corporation tax at the main rate on the section 552 amount, which "
        "a UK real estate investment trust is treated as receiving when it "
        "makes a distribution to a holder of excessive rights without "
        "having taken reasonable steps to prevent it (CTA 2010 section "
        "551). The section 552 amount is (DO x SO + DP x SP) x BRT / MCT, "
        "where the bracket is firm_reit_excessive_rights_distributions, BRT "
        "the basic rate of income tax when the distribution is made (from "
        "2027-28 the property basic rate, Finance Act 2026 Schedule 1 "
        "paragraph 53) and MCT the main rate, so the tax equals the "
        "distributions times BRT. The model reads its property basic rate "
        "parameter, which equals the basic rate of 20% before 2027-28. For "
        "2027-28 Finance Act 2026 section 7 sets the property basic rate at "
        "22%; the parameter holds 24%, which adds the further 2 points "
        "announced at Budget 2026 and not yet enacted. No loss, expense or "
        "allowance may be "
        "set against the amount."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/551",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/552",
        "https://www.gov.uk/hmrc-internal-manuals/investment-funds/ifm22123",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc
        main_rate = p.corporation_tax.main_rate
        basic_rate = p.income_tax.rates.property.basic
        distributions = firm("firm_reit_excessive_rights_distributions", period)
        section_552_amount = distributions * basic_rate / main_rate
        return main_rate * section_552_amount
