from policyengine_uk.model_api import *
from policyengine_core.periods import period as period_
from policyengine_uk.utils.scottish_child_payment import (
    annual_scottish_child_payment,
    qualifying_months,
    weeks_by_terms,
)


def create_scottish_child_payment_baby_bonus_reform() -> Reform:
    """
    Reform that implements SCP baby bonus for children under 1.

    Policy: Children under 1 receive a total weekly amount, the under_one
    parameter: £40 in 2027-28. The "bonus" is implicitly the difference between
    this total and the base rate. In a year with no under_one amount (before
    2027-28, unless a reform sets one), they keep the base rate.

    Source: Scottish Budget 2026-27
    https://www.gov.scot/publications/scottish-budget-2026-2027/pages/7/
    "This will bring the total Scottish Child Payment amount to £40 a week
    for children under 1."
    """

    class scottish_child_payment(Variable):
        label = "Scottish Child Payment"
        documentation = (
            "Scottish Child Payment amount for this child. "
            "Paid to eligible children in families receiving qualifying benefits. "
            "While the baby bonus reform is in effect, a child under 1 receives "
            "the reform's total weekly amount for the year instead, or the "
            "ordinary amount in a year when the reform has none."
        )
        entity = Person
        definition_period = YEAR
        value_type = float
        unit = GBP
        defined_for = "is_scp_eligible"
        reference = [
            "https://www.legislation.gov.uk/ssi/2020/351/contents",
            "https://www.gov.scot/policies/social-security/scottish-child-payment/",
        ]

        def formula(person, period, parameters):
            # Get base SCP rate
            p = parameters(period).gov.social_security_scotland.scottish_child_payment
            age = person("age", period)
            months = qualifying_months(person, period, parameters)
            base_annual = annual_scottish_child_payment(p, age, months)

            # Get reform parameters
            scp_reform = parameters(period).gov.contrib.scotland.scottish_child_payment
            in_effect = scp_reform.in_effect
            under_one = scp_reform.under_one

            # The weeks in which the scheme pays: seven in 2020-21, when it began.
            earlier_weeks, later_weeks = weeks_by_terms(p, months)
            weeks_payable = earlier_weeks * (p.amount > 0) + later_weeks * (
                p.later_terms.amount > 0
            )

            # For under-1s when reform in effect: use under_one total
            # With no positive bonus rate, keep both ordinary rate periods.
            annual_amount = where(
                (age < 1) & in_effect & (under_one > 0),
                under_one * weeks_payable,
                base_annual,
            )

            # Child-level take-up (generated stochastically in dataset)
            would_claim = person("would_claim_scp", period)

            return annual_amount * would_claim

    class reform(Reform):
        def apply(self):
            self.update_variable(scottish_child_payment)

    return reform


def create_scottish_child_payment_reform(parameters, period, bypass: bool = False):
    if bypass:
        return create_scottish_child_payment_baby_bonus_reform()

    p = parameters.gov.contrib.scotland.scottish_child_payment

    # Check if reform is active in current period or next 5 years
    reform_active = False
    current_period = period_(period)

    for i in range(5):
        if p(current_period).in_effect:
            reform_active = True
            break
        current_period = current_period.offset(1, "year")

    if reform_active:
        return create_scottish_child_payment_baby_bonus_reform()
    else:
        return None


scottish_child_payment_reform = create_scottish_child_payment_baby_bonus_reform()


def create_period_aware_scottish_child_payment_reform(parameters, period):
    from policyengine_uk.reforms.reforms import (
        parameter_ever_true,
        apply_period_aware_reform,
    )

    path = "gov.contrib.scotland.scottish_child_payment.in_effect"
    if not parameter_ever_true(parameters, path):
        return None

    def active(root, year):
        return root(year).gov.contrib.scotland.scottish_child_payment.in_effect

    class reform(Reform):
        def apply(self):
            apply_period_aware_reform(
                self,
                create_scottish_child_payment_baby_bonus_reform(),
                ("scottish_child_payment",),
                active,
            )

    return reform
