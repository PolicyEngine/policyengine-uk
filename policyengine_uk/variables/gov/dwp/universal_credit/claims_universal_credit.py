from policyengine_uk.model_api import *
from policyengine_uk.utils.tax_credit_claims import claims_uc


class claims_universal_credit(Variable):
    value_type = bool
    entity = BenUnit
    label = "Claims Universal Credit"
    documentation = (
        "An affirmative household entry for would_claim_uc represents a "
        "claim made. A positive payment reported for a claimant or partner "
        "also records a claim for that year in household entries only. "
        "A family may also claim when DWP moves it off its "
        "legacy benefits or the abolition of income-related ESA reaches its "
        "award (claims_uc_at_legacy_closure). In 2023-24 and 2024-25 a "
        "family that reports Working Tax Credit and either works the hours it "
        "needs or reports Child Tax Credit, with no earlier claim that ended "
        "the award, needs an affirmative entry, a "
        "positive UC payment input, a recorded migration claim or a closure "
        "claim instead of the default choice. Working Tax Credit follows "
        "wtc_terminated_by_universal_credit_claim, retaining an award where "
        "all its claimants have attained the Pension Credit qualifying age. "
        "Universal Credit is "
        "paid only to claiming families. A claim ends the family's Housing "
        "Benefit continuing award and Child Tax Credit, and the claimant's "
        "and partner's income-related ESA (esa_income_report_closed). Once "
        "DWP moves a family off legacy benefits (legacy_benefits_closed) all "
        "its legacy awards end. Housing Benefit for specified or temporary "
        "accommodation survives both a claim and the move (SI 2014/1230 regs "
        "8(3) and 46(2); housing_benefit_eligible), and Universal Credit "
        "then leaves that rent out (uc_housing_costs_element). For other "
        "claimants the model doesn't represent the overlap of Universal "
        "Credit with Income Support and income-based "
        "JSA."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/8",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/46",
        "https://www.legislation.gov.uk/uksi/2013/983/article/4",
    )

    def formula(benunit, period, parameters):
        return claims_uc(benunit, period, parameters)
