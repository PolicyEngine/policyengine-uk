from policyengine_uk.model_api import *
from policyengine_uk.utils.winter_heating import (
    attains_after_qualifying_week,
    is_excluded_relevant_benefit_partner,
)


class winter_fuel_payment_eligible(Variable):
    value_type = bool
    entity = Person
    label = "eligible for the Winter Fuel Payment"
    documentation = (
        "Whether this person is entitled to a Winter Fuel Payment: they have "
        "reached pensionable age in or before the qualifying week, which begins "
        "on the third Monday in September (before the 2024 qualifying week, the "
        "qualifying age for State Pension Credit) and live where the "
        "payment is made, they "
        "are not the partner of the person paid for a couple on a relevant "
        "benefit, and, for the 2024 qualifying week only, they are on a "
        "relevant benefit of their own or their couple's (SI 2024/869 reg "
        "2(2)(b)). Up to the 2023 week and from the 2025 week everyone who "
        "meets the age and residence conditions is entitled (SI 2000/729 reg "
        "2; SI 2025/969 reg 2; NISR 2025/142 reg 2). From 2025-26 the winter fuel payment charge "
        "recovers the payment through income tax from a person whose own "
        "total income exceeds £35,000 and who is not on a relevant benefit "
        "(winter_fuel_payment_charge); entitlement, and so the shared "
        "amounts, are unaffected by it. The deprecated household income test "
        "in gov.dwp.winter_fuel_payment.eligibility.taxable_income_test "
        "applies only in a reform that requires a relevant benefit. In "
        "2022-23 and 2023-24 the model assumes age-qualified residents "
        "qualify, subject to the couple rule. If a long hospital stay, "
        "prison or a care home prevents payment, enter false for that "
        "person and true for each eligible person."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2000/729/regulation/2",
        "https://www.legislation.gov.uk/uksi/2024/869/regulation/2",
        "https://www.legislation.gov.uk/uksi/2024/869/regulation/4",
        "https://www.legislation.gov.uk/uksi/2025/969/regulation/2",
        "https://www.legislation.gov.uk/uksi/2025/969/regulation/4",
        "https://www.legislation.gov.uk/nisr/2025/142/regulation/2",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.dwp.winter_fuel_payment.eligibility
        country = person.household("country", period).decode_to_str()
        resident = np.isin(country, p.countries)
        # SI 2000/729 reg 2(1)(b): "has attained the qualifying age for state
        # pension credit". From 16 September 2024, SI 2024/869 reg 2(1)(a)
        # uses "has reached pensionable age" (also SI 2025/969 reg 2(a)).
        # The statutory ages coincide in these later years, but a reform
        # can change their timetables independently.
        # Both ages must be reached in or before the qualifying week; the
        # model's age tests read 6 October.
        age_eligible = where(
            period.start.year >= 2024,
            person("is_SP_age", period)
            & ~attains_after_qualifying_week(
                person, period, person("state_pension_age", period)
            ),
            person("has_attained_state_pension_credit_qualifying_age", period)
            & ~attains_after_qualifying_week(
                person, period, person("state_pension_credit_qualifying_age", period)
            ),
        )
        pension_age = age_eligible | (not p.state_pension_age_requirement)
        qualifies = resident & pension_age
        on_relevant_benefit = person(
            "is_on_winter_fuel_payment_relevant_benefit", period
        )
        income_test = p.taxable_income_test
        # The deprecated test admits total income equal to the limit, as the
        # charge it stood in for reaches only total income that "exceeds
        # £35,000" (ITEPA 2003 s.681I(1)(b)).
        meets_income_test = (
            person.household.any(
                age_eligible
                & (person("total_income", period) <= income_test.maximum_taxable_income)
            )
            & np.isin(country, ["ENGLAND", "WALES"])
            & income_test.use_maximum_taxable_income
        )
        meets_means_condition = (
            on_relevant_benefit | (not p.require_benefits) | meets_income_test
        )
        excluded = is_excluded_relevant_benefit_partner(
            person,
            period,
            qualifies,
            on_relevant_benefit,
            p,
        )
        return qualifies & meets_means_condition & ~excluded
