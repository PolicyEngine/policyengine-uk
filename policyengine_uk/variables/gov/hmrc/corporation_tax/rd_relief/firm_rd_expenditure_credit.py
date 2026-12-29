from policyengine_uk.model_api import *


class firm_rd_expenditure_credit(Variable):
    value_type = float
    entity = Firm
    label = "Firm R&D expenditure credit"
    documentation = (
        "R&D expenditure credit on qualifying expenditure for a company that "
        "does not claim SME relief: the merged scheme credit from April 2024 "
        "and the large-company credit before, at 49% rather than the general "
        "rate where the R&D is in a ring fence trade. The credit is a taxable receipt "
        "of the trade and is set against corporation tax; "
        "firm_rdec_excess_payable gives the part paid out after the notional "
        "tax deduction."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1042G",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/104M",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.corporation_tax.rd_relief
        rate = where(
            firm("firm_rd_in_ring_fence_trade", period),
            p.ring_fence.expenditure_credit_rate,
            p.expenditure_credit.rate,
        )
        is_company = (
            firm("firm_legal_form", period)
            == firm("firm_legal_form", period).possible_values.COMPANY
        )
        eligible = is_company & ~firm("firm_claims_rd_sme_relief", period)
        return where(eligible, rate * firm("firm_qualifying_rd_expenditure", period), 0)
