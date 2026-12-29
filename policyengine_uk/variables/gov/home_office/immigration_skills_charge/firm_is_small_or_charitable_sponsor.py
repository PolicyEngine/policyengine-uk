from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_is_small_or_charitable_sponsor(Variable):
    value_type = bool
    entity = Firm
    label = "Firm is a small or charitable sponsor for the immigration skills charge"
    documentation = (
        "Whether the firm is a small or charitable sponsor (Immigration "
        "Skills Charge Regulations 2017 reg. 2): a company subject to the "
        "small companies regime (firm_in_small_companies_regime), a charity "
        "(firm_is_charity: any charity within the Charities Act 2011 s.1, the "
        "Charities Act (Northern Ireland) 2008 s.1 or the Scottish Charity "
        "Register, excepted and exempt charities included, not only registered "
        "ones, so set firm_is_charity for any of them), or a person employing "
        "no more than "
        "gov.home_office.immigration_skills_charge.small_sponsor_max_employees "
        "employees (firm_employees). The three limbs are alternatives. A firm "
        "that supplies no firm_employees reads 0 employees and is small: a "
        "sponsor with no employees is small in law, and the model cannot tell "
        "0 from unset, so a sponsoring firm must supply firm_employees. Not "
        "modelled: when the size test is applied, and a balance sheet test for "
        "the small companies regime (the firm supplies the regime flag)."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2017/499/regulation/2"

    def formula_2017(firm, period, parameters):
        p = parameters(period).gov.home_office.immigration_skills_charge
        few_employees = firm("firm_employees", period) <= p.small_sponsor_max_employees
        return (
            firm("firm_in_small_companies_regime", period)
            | firm("firm_is_charity", period)
            | few_employees
        )
