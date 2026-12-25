import numpy as np

from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input


PENCE_PER_POUND = 100


def _to_pence(amount):
    # The public inputs are already assessed whole pennies. Normalize their
    # floating-point representation before subtracting or testing the minimum.
    return np.rint(np.asarray(amount, dtype=np.float64) * PENCE_PER_POUND).astype(
        np.int64
    )


class jsa_contrib_assessed_age(Variable):
    value_type = float
    entity = Person
    label = "Age for assessed contribution-based Jobseeker’s Allowance"
    definition_period = YEAR
    unit = "year"

    def formula(person, period, parameters):
        return person("age", period)


class jsa_contrib_calculated(Variable):
    value_type = float
    entity = Person
    label = "Calculated contribution-based Jobseeker's Allowance"
    documentation = (
        "Financial award for complete whole payable benefit weeks of an "
        "externally assessed ordinary Great Britain claim. All included weeks "
        "must share the supplied penny-precision earnings and qualifying "
        "pension amounts and the applicable age rate. Weeks are paid only in a "
        "year for which the week count was itself supplied."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "jsa_contrib_use_assessed_award"
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/378/regulation/49",
        "https://www.legislation.gov.uk/uksi/2013/378/regulation/50",
        "https://www.legislation.gov.uk/uksi/2013/378/regulation/51",
        "https://www.legislation.gov.uk/uksi/2013/378/regulation/52",
        "https://www.legislation.gov.uk/uksi/2013/378/regulation/59",
        "https://www.legislation.gov.uk/uksi/2013/378/schedule",
        "https://www.legislation.gov.uk/ukpga/1995/18/section/5",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.dwp.JSA.contrib
        rate = where(
            person("jsa_contrib_assessed_age", period) < p.higher_rate_age,
            p.amount_18_24,
            p.amount_over_25,
        )
        earnings_pence = _to_pence(
            person("jsa_contrib_assessed_weekly_net_earnings", period)
        )
        pension_pence = _to_pence(person("jsa_contrib_assessed_weekly_pension", period))
        # Reg. 59 and Schedule para. 5: the ordinary earnings case only.
        earnings_deduction = max_(earnings_pence - _to_pence(p.earn_disregard), 0)
        # Reg. 51: the supplied aggregate already excludes survivor payments.
        pension_deduction = max_(pension_pence - _to_pence(p.pension_disregard), 0)
        weekly_pence = max_(_to_pence(rate) - earnings_deduction - pension_deduction, 0)
        # Reg. 52 tests the weekly allowance before multiplying payable weeks.
        weekly_pence = where(
            weekly_pence >= _to_pence(p.minimum_weekly_amount), weekly_pence, 0
        )
        # Section 5(1) of the 1995 Act allows 182 days for one NI-year pair, not
        # 182 days a year. The engine carries an input into later years that
        # have none, so pay only weeks supplied for this year.
        weeks = person("jsa_contrib_assessed_payable_weeks", period)
        if not is_supplied_input(
            person, "jsa_contrib_assessed_payable_weeks", period, weeks
        ):
            return person.empty_array()
        payable_weeks = min_(max_(weeks, 0), p.maximum_payable_weeks)
        conditions_met = person("jsa_contrib_assessed_conditions_met", period)
        would_claim = person("would_claim_jsa_contrib", period)
        return where(
            conditions_met & would_claim,
            weekly_pence * payable_weeks / PENCE_PER_POUND,
            0,
        )
