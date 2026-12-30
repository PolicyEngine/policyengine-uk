from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.wtc_report_closed import (
    entered_choice,
    entered_payment,
)


class claims_universal_credit(Variable):
    value_type = bool
    entity = BenUnit
    label = "Claims Universal Credit"
    documentation = (
        "Whether this family claims Universal Credit: it would claim it "
        "anyway (would_claim_uc), or it claims when DWP moves it off its "
        "legacy benefits or the abolition of income-related ESA reaches its "
        "award (claims_uc_at_legacy_closure). In 2023-24 and 2024-25 a "
        "family reporting Working Tax Credit needs an affirmative entry, "
        "a positive UC payment input or a closure claim instead of the "
        "default choice. Working Tax Credit follows "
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
        choice = benunit("would_claim_uc", period)
        if 2023 <= period.start.year <= 2024:
            reported = add(benunit, period, ["working_tax_credit_reported"]) > 0
            choice = where(
                reported,
                entered_choice(benunit, period) | entered_payment(benunit, period),
                choice,
            )
        return choice | benunit("claims_uc_at_legacy_closure", period)
