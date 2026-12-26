from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_amount
from policyengine_uk.utils.supplied_inputs import is_supplied_input


class tax_credits_relevant_income(Variable):
    value_type = float
    entity = BenUnit
    label = "Relevant income for Tax Credits"
    documentation = (
        "The income a tax credit award is based on (TCA 2002 s.7(3)), before "
        "s.7(2) lifts the income test. It is the previous year's income where "
        "the current year's is no more than the rise disregard above it or "
        "the fall disregard below it. After a bigger rise it is the current "
        "year's income less the rise disregard, and after a bigger fall the "
        "current year's plus the fall disregard. Where "
        "tax_credits_previous_year_income is not entered, it is the current "
        "year's income unchanged. Only the comparison deducts grossed-up "
        "Gift Aid and gross member pension contributions from calculated "
        "income. An entered current income already includes both deductions."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2002/21/section/7",
        "https://www.legislation.gov.uk/uksi/2002/2006/regulation/3",
        "https://www.legislation.gov.uk/uksi/2002/2008/regulation/5",
    )

    def formula(benunit, period, parameters):
        means_test = parameters(period).gov.dwp.tax_credits.means_test
        current = benunit("tax_credits_current_year_income", period)
        previous = benunit("tax_credits_previous_year_income", period)
        if not np.any(previous >= 0):
            return current

        net = exact_amount(current)
        if not is_supplied_input(
            benunit, "tax_credits_current_year_income", period, current
        ):
            # Reg 3(7)(b) and (c). Only the claimants' deductions count.
            claimants = benunit.members("is_claimant_or_partner", period)
            gifts = add_for_members(benunit, period, ["gift_aid_grossed_up"], claimants)
            pensions = add_for_members(
                benunit, period, ["pension_contributions"], claimants
            )
            net = max_(0, net - exact_amount(gifts) - exact_amount(pensions))
        # Section 7(3)(a) to (d) together keep the previous year's income
        # within the two disregards of the current year's.
        lowest = net - means_test.income_rise_disregard
        highest = net + means_test.income_fall_disregard
        compared = min_(max_(exact_amount(previous), lowest), highest)
        return where(previous >= 0, compared, current)
