from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input


class income_support_for_annual_tests(Variable):
    value_type = float
    entity = BenUnit
    label = "Income Support for undated benefit receipt tests"
    definition_period = YEAR
    unit = GBP
    documentation = (
        "For a yes/no test with no qualifying date, keep the annual statutory "
        "pay assessment. An award arising only in weeks without statutory "
        "pay cannot establish receipt on a particular date or throughout "
        "the year. An award that somebody entered passes every test. The "
        "amount of Income Support itself and the mortgage loan use the award "
        "for the weeks it is due."
    )
    reference = "https://www.legislation.gov.uk/uksi/1987/1967/regulation/32"

    def formula(benunit, period, parameters):
        paid = benunit("income_support", period)
        if not (paid > 0).any() or is_supplied_input(
            benunit, "income_support", period, paid
        ):
            return paid
        person = benunit.members
        timed = person.empty_array() > 0
        for name in ("statutory_maternity_pay", "statutory_paternity_pay"):
            weeks = person(name + "_weeks", period)
            timed |= (
                (weeks > 0)
                & (weeks < WEEKS_IN_YEAR)
                & (person(name + "_received", period) > 0)
            )
        member = person("is_claimant_or_partner", period)
        affected = benunit.any(member & timed) & (paid > 0)
        if not affected.any():
            return paid
        # The existing MA calculation gives a positive award if the
        # weeks outside both adults' spells leave a shortfall.
        maternity = max_(0, person("maternity_allowance", period)) * member
        duration = person("maternity_allowance_weeks", period)
        if period.start.year >= 2015:
            rate = parameters(
                period
            ).gov.dwp.tax_credits.means_test.statutory_parental_pay.weekly_rate
            duration = where(duration == -1, maternity / max_(rate, 0.01), duration)
        partial = (duration > 0) & (duration < WEEKS_IN_YEAR)
        income = benunit("income_support_applicable_income", period) - where(
            benunit("income_support_counts_untaxed_benefits", period),
            benunit.sum(maternity * partial),
            0,
        )
        amount = benunit("income_support_applicable_amount", period)
        withdrawal = parameters(
            period
        ).gov.dwp.income_support.means_test.withdrawal_rate
        return where(affected & (income * withdrawal >= amount), 0, paid)
