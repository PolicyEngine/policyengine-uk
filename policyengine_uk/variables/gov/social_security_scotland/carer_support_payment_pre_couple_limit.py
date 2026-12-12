from policyengine_uk.model_api import *
from policyengine_uk.utils.pence import stored_pence


class carer_support_payment_pre_couple_limit(Variable):
    value_type = float
    entity = Person
    label = "Carer Support Payment before the couple and overlap restrictions"
    documentation = (
        "The existing age, caring, earnings and take-up calculation before "
        "the same-person couple restriction and overlapping-benefit adjustment. "
        "This candidate amount is not final entitlement or payment."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/asp/2018/9/part/4",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/3",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/4",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/5",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/16",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/14",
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
        # Reg 5(1): only care of a person to whom a qualifying disability
        # benefit is normally payable counts, which the model takes to hold
        # unless the input says otherwise.
        meets_hours = (weekly_care_hours >= csp.min_hours) & person(
            "cares_for_severely_disabled_person", period
        )
        receives_ca = person("carers_allowance_reported", period) > 0
        would_claim = person("would_claim_carers_allowance", period)
        earnings = person("carers_allowance_earnings", period)
        # Schedule 2 paragraph 4 disregards an adverse fraction of a penny.
        # Compare the rounded weekly earnings with the limit in pence.
        rounding_pence = csp.earnings_rounding_precision * 100
        weekly_pence = (
            np.floor(stored_pence(earnings) / (WEEKS_IN_YEAR * rounding_pence))
            * rounding_pence
        )
        limit_pence = np.round(csp.earnings_limit * 100, 6)
        meets_earnings = weekly_pence <= limit_pence
        eligible = (
            in_scotland
            & csp_in_effect
            & (meets_hours | receives_ca)
            & meets_earnings
            & meets_age_condition
            & would_claim
        )
        return eligible * csp.rate * WEEKS_IN_YEAR
