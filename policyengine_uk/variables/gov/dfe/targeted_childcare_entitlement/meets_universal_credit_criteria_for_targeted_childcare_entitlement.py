from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import whole_pence

LATEST_PERIOD = "targeted_childcare_earned_income_latest_assessment_period"
SECOND_LATEST_PERIOD = (
    "targeted_childcare_earned_income_second_latest_assessment_period"
)
THIRD_LATEST_PERIOD = "targeted_childcare_earned_income_third_latest_assessment_period"


class meets_universal_credit_criteria_for_targeted_childcare_entitlement(Variable):
    value_type = bool
    entity = BenUnit
    label = "meets Universal Credit criteria for targeted childcare entitlement"
    documentation = (
        "Before April 2018, any Universal Credit qualifies. From April "
        "2018, the parents must receive Universal Credit with earned "
        "income, as Universal Credit calculates it and before the work "
        "allowance, not exceeding the limit. The regulation tests the "
        "assessment period before the request, or else the latest two or three "
        "together. The model does so where their earned income is supplied "
        "(targeted_childcare_earned_income_latest_assessment_period). "
        "Otherwise it tests the year's earned income against £15,400, the "
        "yearly income the three limits are twelfths of."
    )
    definition_period = YEAR
    reference = dict(
        title=(
            "Local Authority (Duty to Secure Early Years Provision Free of "
            "Charge) Regulations 2014 reg. 1(2) to (6)"
        ),
        href="https://www.legislation.gov.uk/uksi/2014/2147/regulation/1",
    )

    def formula(benunit, period, parameters):
        # SI 2014/2147 reg. 1(2) via Education Act 1996 s. 512ZB(4)
        # and SI 2013/650 art. 2 required only receipt.
        return benunit("universal_credit", period) > 0

    # SI 2018/146 commenced on 1 April. Annual rules use 30 April.
    def formula_2018(benunit, period, parameters):
        p = parameters(period).gov.dfe.targeted_childcare_entitlement

        # Check if receiving Universal Credit
        uc = benunit("universal_credit", period)

        # Reg. 1(3)(a): "earned income" means income for the purposes of
        # Chapter 2 of Part 6 of the Universal Credit Regulations 2013, and
        # reg. 1(3)(c) reads the limit against a couple's combined income.
        # Chapter 2 is each person's earnings after their own tax, National
        # Insurance and pension contributions, with the minimum income floor
        # (reg. 62). The work allowance is in reg. 22 (Part 3, the award), so
        # it is not deducted here.
        earned_income = benunit("uc_earned_income_before_work_allowance", period)

        # Compare to the penny: earnings that add up to the limit in pounds and
        # pence can come out a fraction of a penny above it.
        within_limit = whole_pence(earned_income) <= whole_pence(
            p.income_limit.universal_credit
        )

        # Reg. 1(4) to (6): earned income in the latest assessment period, the
        # latest two together, or the latest three, each against its own limit.
        # A period counts only if the parent had it and every later one.
        limits = p.income_limit.assessment_periods
        has_period = np.ones(benunit.count, dtype=bool)
        total = np.zeros(benunit.count)
        within_a_period_limit = np.zeros(benunit.count, dtype=bool)
        for variable, limit in (
            (LATEST_PERIOD, limits.latest),
            (SECOND_LATEST_PERIOD, limits.latest_two),
            (THIRD_LATEST_PERIOD, limits.latest_three),
        ):
            amount = benunit(variable, period)
            has_period = has_period & (amount >= 0)
            total = total + whole_pence(amount)
            within_a_period_limit |= has_period & (total <= whole_pence(limit))
        # The periods are tested only while the limits are in force.
        test_periods = (benunit(LATEST_PERIOD, period) >= 0) & (limits.latest_three > 0)

        return (uc > 0) & where(test_periods, within_a_period_limit, within_limit)
