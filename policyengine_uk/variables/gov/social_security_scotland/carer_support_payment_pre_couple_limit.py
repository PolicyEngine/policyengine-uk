from policyengine_uk.model_api import *


class carer_support_payment_pre_couple_limit(Variable):
    value_type = float
    entity = Person
    label = "Carer Support Payment before the couple and overlap restrictions"
    documentation = (
        "The annual candidate amount before the same-person couple restriction "
        "and overlapping-benefit reduction. The model starts in 2025–26. "
        "The statutory rollout started in November 2023 and reached all of "
        "Scotland on 4 November 2024. The model gives 52 weekly rates when "
        "the carer meets its Scottish residence, age, care, earnings and "
        "take-up conditions. It uses a reported carer award as evidence "
        "of qualifying care when the care inputs do not show it. "
        "It compares annual Carer's Allowance net earnings with 52 times "
        "the weekly earnings limit, allowing for the favourable "
        "fractional-penny rule. It approximates constant earnings and cannot "
        "apply the award-week test or, from 16 November 2025, the "
        "preceding-award-week test. It omits the education and detailed "
        "residence and presence rules and the exclusions for concurrent "
        "entitlement to certain other benefits."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/asp/2018/9/section/28",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/1/made",
        "https://www.legislation.gov.uk/ssi/2024/173/made",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/3",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/4",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/5",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/6",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/12",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/13",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/14",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/16",
        "https://www.legislation.gov.uk/ssi/2023/302/schedule/2/paragraph/4",
    )

    def formula(person, period, parameters):
        in_scotland = person.household("country", period).decode_to_str() == "SCOTLAND"
        csp_in_effect = period.start.year >= 2025
        if not csp_in_effect:
            return person.empty_array()
        csp = parameters(period).gov.social_security_scotland.carer_support_payment
        meets_age_condition = person("age", period) >= csp.min_age
        weekly_care_hours = person("care_hours", period)
        # Reg. 5(1) counts care for a recipient of a qualifying disability
        # benefit. The model assumes this condition unless the input
        # says otherwise.
        meets_hours = (weekly_care_hours >= csp.min_hours) & person(
            "cares_for_severely_disabled_person", period
        )
        receives_ca = person("carers_allowance_reported", period) > 0
        would_claim = person("would_claim_carers_allowance", period)
        earnings = person("carers_allowance_earnings", period)
        # Schedule 2 paragraph 4 disregards an adverse fraction of a penny.
        # The first excluded weekly amount is the limit plus one penny.
        # Compare annual amounts in the reader's dtype so the encoded exact
        # penny boundary is not admitted through scalar/array rounding.
        first_excluded_annual_earnings = np.asarray(
            (csp.earnings_limit + csp.earnings_rounding_precision) * WEEKS_IN_YEAR,
            dtype=earnings.dtype,
        )
        meets_earnings = earnings < first_excluded_annual_earnings
        eligible = (
            in_scotland
            & csp_in_effect
            & (meets_hours | receives_ca)
            & meets_earnings
            & meets_age_condition
            & would_claim
        )
        return eligible * csp.rate * WEEKS_IN_YEAR
