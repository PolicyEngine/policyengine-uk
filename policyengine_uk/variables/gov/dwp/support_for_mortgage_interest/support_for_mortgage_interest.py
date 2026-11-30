from policyengine_uk.model_api import *
from policyengine_uk.utils.excise import fiscal_year_segments


class support_for_mortgage_interest(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = GBP
    label = "Support for Mortgage Interest loan"
    documentation = (
        "Annual loan available to a benefit unit that occupies its own home, "
        "has qualifying loan capital and meets the benefit and waiting "
        "conditions at the start of the tax year. The model uses positive "
        "qualifying benefit awards, weights changes in the standard rate by "
        "days and reflects the closure of income-related ESA. It uses the "
        "supplied qualifying capital, assumes the claimant accepts the offer "
        "and meets the security and information conditions, and excludes "
        "non-dependant and insurance deductions."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2017/725/2026-04-06",
        "https://www.legislation.gov.uk/uksi/2023/226/regulation/2/made",
        "https://www.legislation.gov.uk/nisr/2017/176/2026-04-06",
        "https://www.gov.uk/support-for-mortgage-interest/what-youll-get",
    )

    def formula_2024(benunit, period, parameters):
        p = parameters(period).gov.dwp.support_for_mortgage_interest
        tenure = benunit("benunit_tenure_type", period)
        owner = (tenure == tenure.possible_values.OWNED_WITH_MORTGAGE) | (
            tenure == tenure.possible_values.OWNED_OUTRIGHT
        )

        uc = benunit("universal_credit", period) > 0
        pc = benunit("pension_credit", period) > 0
        legacy = benunit("in_receipt_of_income_support_jsa_ib_or_esa_ir", period)
        waived = benunit("smi_waiting_period_waived", period)
        uc_wait = (
            benunit("smi_completed_uc_assessment_periods", period)
            >= p.uc_qualifying_assessment_periods
        )
        legacy_wait = (
            benunit("smi_completed_legacy_benefit_weeks", period)
            >= p.legacy_qualifying_weeks
        )
        eligible = owner & (
            pc | (uc & (uc_wait | waived)) | (legacy & (legacy_wait | waived))
        )

        higher_cap = uc | benunit("smi_modified_rules_apply", period)
        cap = where(higher_cap, p.higher_capital_limit, p.lower_capital_limit)
        balance = max_(0, benunit("smi_qualifying_loan_balance", period))
        adaptations = max_(0, benunit("smi_qualifying_adaptation_loan_balance", period))
        capital = min_(balance, cap) + adaptations

        # A Pension Credit award can consist solely of Savings Credit.
        pc_excess_income = where(
            pc,
            max_(
                0,
                benunit("pension_credit_income", period)
                - benunit("minimum_guarantee", period),
            ),
            0,
        )
        # Read the dated schedule before any parameter snapshot is taken.
        raw_parameters = benunit.simulation.tax_benefit_system.parameters
        schedule = (
            raw_parameters.gov.dwp.support_for_mortgage_interest.standard_interest_rate
        )
        annual_loan = benunit.empty_array()
        for rates, share in fiscal_year_segments(
            {"standard_interest_rate": schedule}, period.start.year
        ):
            annual_loan += (
                max_(0, capital * rates.standard_interest_rate - pc_excess_income)
                * share
            )

        person = benunit.members
        esa_share = benunit.max(
            where(
                person("is_claimant_or_partner", period),
                person("esa_income_payable_share", period),
                0,
            )
        )
        has_other_route = (
            uc
            | pc
            | (benunit("income_support", period) > 0)
            | (benunit("claimant_or_partner_jsa_income", period) > 0)
        )
        payable_share = where(has_other_route, 1, esa_share)
        return annual_loan * eligible * payable_share
