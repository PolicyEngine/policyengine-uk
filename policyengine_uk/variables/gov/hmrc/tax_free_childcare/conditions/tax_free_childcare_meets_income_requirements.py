from policyengine_uk.model_api import *


class tax_free_childcare_meets_income_requirements(Variable):
    value_type = bool
    entity = Person
    label = "income eligible for the tax-free childcare"
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2015/448/regulation/9",
        "https://www.legislation.gov.uk/uksi/2015/448/regulation/12",
        "https://www.legislation.gov.uk/uksi/2015/448/regulation/13",
        "https://www.legislation.gov.uk/uksi/2015/448/regulation/15",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.hmrc.tax_free_childcare

        expected_income = person(
            "tax_free_childcare_expected_declaration_period_income",
            period,
        )

        # Get minimum wage rate using existing variable
        min_wage_rate = person("minimum_wage", period)

        required_threshold = (
            min_wage_rate * p.minimum_weekly_hours * p.income.declaration_period_weeks
        )
        meets_minimum_income = expected_income >= required_threshold
        in_start_up_period = person(
            "tax_free_childcare_self_employment_start_up_period",
            period,
        )
        # Reg 13(2)(b): a person regarded as in paid work through caring or
        # incapacity has expected income equal to the minimum weekly income.
        regarded_as_in_paid_work = person(
            "tax_free_childcare_regarded_as_in_paid_work", period
        )

        # Reg 12(2)(b): this reported status asserts the listed absence,
        # prior qualifying work and any applicable child/account window.
        # Statutory pay or the broader reg 14 leave flag alone is insufficient.
        qualifying_temporary_absence = person(
            "tax_free_childcare_qualifying_temporary_absence", period
        )

        # Get adjusted net income and check against max threshold
        ani = person("adjusted_net_income", period)
        within_income_limit = (ani <= p.income.income_limit) | person(
            "tax_free_childcare_critical_worker_income_exception", period
        )

        return (
            meets_minimum_income
            | in_start_up_period
            | regarded_as_in_paid_work
            | qualifying_temporary_absence
        ) & within_income_limit
