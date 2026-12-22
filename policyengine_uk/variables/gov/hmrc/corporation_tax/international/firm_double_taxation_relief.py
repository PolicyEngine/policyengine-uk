from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_double_taxation_relief(Variable):
    value_type = float
    entity = Firm
    label = "Firm double taxation relief"
    documentation = (
        "Credit for foreign tax against corporation tax (Taxation "
        "(International and Other Provisions) Act 2010 s.18(2)): the "
        "creditable foreign tax (firm_double_taxation_relief_foreign_tax), "
        "limited to the corporation tax attributable to the doubly taxed "
        "income, R times IG (s.42(2)), and to the corporation tax left after "
        "community investment tax relief, which the CT600 deducts first "
        "(box 445). R is firm_double_taxation_relief_rate, "
        "the company's average rate outside the ring fence. IG is "
        "firm_double_taxation_relief_income, capped at taxable total profits "
        "outside the ring fence, as the company may set losses and other "
        "deductions against its UK profits first (s.52(2)). The credit "
        "reduces the corporation tax chargeable, so it comes before the R&D "
        "expenditure credit and the creative expenditure credits, which "
        "discharge the company's remaining liability to pay corporation tax "
        "(Corporation Tax Act 2009 s.1042I and s.1179CC, step 1). On the "
        "CT600 it is box 450, claimed against corporation tax chargeable "
        "(box 440); the credits are boxes 530 and 541. The law applies the limit source by "
        "source; with one pooled input, foreign tax above the UK rate on one "
        "source can cover UK tax on another, overstating the credit, so "
        "supply the foreign tax already limited source by source where "
        "rates differ. Not modelled: carrying unrelieved foreign tax on a "
        "foreign permanent establishment back or forward (s.73), relief by "
        "deduction instead of credit (s.112), the further limits of ss.43 "
        "to 51, credit against the bank surcharge (CTA 2010 s.269DL) and "
        "against ring fence profits, and credit against the CFC charge, "
        "where foreign tax is creditable tax instead (firm_cfc_charge)."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/8/section/18",
        "https://www.legislation.gov.uk/ukpga/2010/8/section/42",
        "https://www.legislation.gov.uk/ukpga/2010/8/section/52",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1042I",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1179CC",
        "https://www.gov.uk/guidance/the-company-tax-return-guide",
    )

    def formula(firm, period, parameters):
        foreign_tax = max_(firm("firm_double_taxation_relief_foreign_tax", period), 0)
        taxable = firm("firm_taxable_profit_outside_ring_fence", period)
        income = clip(firm("firm_double_taxation_relief_income", period), 0, taxable)
        limit = firm("firm_double_taxation_relief_rate", period) * income
        # CITR comes first (CT600 box 445 before box 450).
        tax_left = max_(
            firm("corporation_tax_before_credits", period)
            - firm("firm_community_investment_tax_relief", period),
            0,
        )
        return min_(min_(foreign_tax, limit), tax_left)
