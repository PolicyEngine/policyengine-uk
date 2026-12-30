from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import MONTHS_FROM_TAX_YEAR_START_TO_MID_YEAR
from policyengine_uk.utils.income_tax import (
    cps_debit_for_comparison,
    personal_allowance_amount,
    supplied_tax_input,
    statutory_marriage_allowance_value,
)
from policyengine_uk.utils.income_tax_reductions import (
    tax_left_after_earlier_reductions,
)

# What ``allowances`` adds up besides the personal allowance.
OTHER_RELIEFS_IN_ALLOWANCES = (
    "blind_persons_allowance",
    "blind_persons_allowance_from_claim",
    "covenanted_payments",
    "charitable_investment_gifts",
    "other_deductions",
    "pension_contributions_relief",
)


class pension_tax_allowance(Variable):
    value_type = float
    entity = Person
    label = "Pension Tax Allowance"
    documentation = (
        "Income Tax reduction for people over State Pension age or reaching it "
        "in the tax year, from 2027-28 to 2029-30. The full allowance is 20% of "
        "the full new State Pension above the Personal Allowance, rounded up to "
        "the pound (£94 in 2027-28). It falls by £1 for every £3 of total "
        "income above the full new State Pension, which is the tax year's 52 "
        "weeks at the weekly rate, so it follows any change to that rate "
        "(£13,036.40 in 2027-28, as in HM Treasury's explainer). It is "
        "non-refundable: it is "
        "deducted at Step 6 after the reductions listed before it in "
        "step_6_tax_reductions, only so far as there is Step 5 tax left, "
        "and it does not change the Personal Allowance. Where a reform "
        "raises the allowance of pensioners and allowances is entered, the "
        "raised allowance counts only as far as the entered total holds it, "
        "unless that total, without its other reliefs, is below the ordinary "
        "Personal Allowance."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Budget 2026, paragraph 6.182",
            href="https://assets.publishing.service.gov.uk/media/6ae1ec57bdb574cf1c9b3f12/E03668986_HMT_Budget_2026_ELAY__2_.pdf#page=135",
        ),
        dict(
            title="HM Treasury, Pension Tax Allowance explainer",
            href="https://www.gov.uk/government/publications/pension-tax-allowance-explainer/pension-tax-allowance-explainer",
        ),
        dict(
            title="Income Tax Act 2007, s. 23 (Step 6) and s. 29(2)-(3)",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/29",
        ),
    ]

    def formula(person, period, parameters):
        gov = parameters(period).gov
        income_tax = gov.hmrc.income_tax
        p = income_tax.reliefs.pension_tax_allowance
        # The explainer's threshold is the full annual value of the new State
        # Pension, "the total income you are entitled to receive within the
        # tax year": 52 weeks at the weekly rate.
        new_state_pension = gov.dwp.state_pension.new_state_pension
        threshold = WEEKS_IN_YEAR * new_state_pension.amount
        personal_allowance = personal_allowance_amount(person, period, gov)
        # A supplied total of allowances replaces the pensioner increase. The
        # increase counts here only as far as that total holds it, after the
        # other reliefs in it that are known. The rest counts as allowance.
        ordinary = income_tax.allowances.personal_allowance.amount
        if gov.contrib.conservatives.pensioner_personal_allowance > ordinary:
            supplied = supplied_tax_input(person, "allowances", period)
            if supplied is not None:
                # The total comes after an election; this allowance before it.
                held = supplied + statutory_marriage_allowance_value(
                    person, "marriage_allowance_relinquished", period
                )
                for relief in OTHER_RELIEFS_IN_ALLOWANCES:
                    held = held - person(relief, period)
                # The tax gives the gift back to a couple with a full transfer.
                restored = cps_debit_for_comparison(person, period)
                if restored is not None:
                    held = held + restored
                # Stored amounts carry fractions of a penny.
                held = np.round(np.asarray(held, dtype=float), 2)
                # Less than the ordinary allowance: something was given away or
                # is missing, and the total can't say whether the increase was
                # there.
                personal_allowance = where(
                    held < ordinary, personal_allowance, min_(personal_allowance, held)
                )
        # The explainer rounds 20% of £466.40 (£93.28) up to £94, and tapers
        # from £94: Jonathan, £150 above the threshold, gets £94 - £50 = £44.
        # Rounding to a millionth first keeps a whole-pound value whole.
        full = np.ceil(np.round(p.rate * max_(0, threshold - personal_allowance), 6))
        excess = max_(0, person("total_income", period) - threshold)
        allowance = max_(0, full - p.taper * excess)
        # Over State Pension age or reaching it within the tax year: attaining
        # it before 6 April of the next year, six months after 6 October.
        eligible = (
            person("months_since_state_pension_age", period)
            > -MONTHS_FROM_TAX_YEAR_START_TO_MID_YEAR
        )
        tax_left = tax_left_after_earlier_reductions(
            person, period, income_tax, "pension_tax_allowance"
        )
        return p.in_effect * eligible * min_(allowance, tax_left)
