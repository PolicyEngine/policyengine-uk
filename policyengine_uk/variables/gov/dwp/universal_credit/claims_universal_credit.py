from policyengine_uk.model_api import *


class claims_universal_credit(Variable):
    value_type = bool
    entity = BenUnit
    label = "Claims Universal Credit"
    documentation = (
        "Whether this family claims Universal Credit: it would claim it "
        "anyway (would_claim_uc), or it claims when DWP moves it off its "
        "legacy benefits or the abolition of income-related ESA reaches its "
        "award (claims_uc_at_legacy_closure). The model assumes no claims before "
        "operation (is_universal_credit_in_operation), which starts in 2018-19 "
        "in Northern Ireland. Explicit claims and awards override this default. "
        "A positive award blocks assumed claims but leaves reported tax credits "
        "subject to their own rules. Before rollout a working-age family "
        "there with no reports or only tax credit reports can claim tax "
        "credits (can_claim_tax_credits_before_uc), Housing Benefit, Income "
        "Support, income-related ESA or income-based JSA (utils/ni_awards.py). "
        "In a simulation built from data they come from reports only. "
        "Working Tax Credit follows "
        "wtc_terminated_by_universal_credit_claim, retaining an award where "
        "all its claimants have attained the Pension Credit qualifying age. "
        "Only claiming families get a calculated Universal Credit award. "
        "A claim ends the family's Housing "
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
        "https://www.legislation.gov.uk/nisr/2017/190/article/4/made",
    )

    def formula(benunit, period, parameters):
        would_claim = benunit("would_claim_uc", period) | benunit(
            "claims_uc_at_legacy_closure", period
        )
        return would_claim & benunit("is_universal_credit_in_operation", period)
