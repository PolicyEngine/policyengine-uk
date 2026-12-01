from policyengine_uk.model_api import *
from policyengine_uk.utils.winter_heating import (
    is_excluded_relevant_benefit_partner,
)


class pawhp_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for the Pension Age Winter Heating Payment"
    documentation = (
        "Whether the model treats the person as eligible for Pension Age "
        "Winter Heating Payment. The model uses annual household country "
        "and tests pensionable age on 6 October. For the 2024 "
        "qualifying week it also requires a relevant benefit. It selects "
        "one eligible payee per couple on a relevant benefit. For the 2025 "
        "qualifying week, regulation 10(8) applied the partner rule only to "
        "the payment amount. A literal reading of regulation 9(d) therefore "
        "excludes only a partner entitled to a relevant benefit in their "
        "own right. The model applies its one-payment convention in 2025 "
        "as in 2024 and from April 2026. It omits the qualifying-week "
        "hospital and custody exclusions, the 2024 care home or independent "
        "hospital exclusion, and the relevant-benefit residential care "
        "exclusion from 2025."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ssi/2024/351/regulation/5",
        "https://www.legislation.gov.uk/ssi/2024/351/regulation/6",
        "https://www.legislation.gov.uk/ssi/2024/351/regulation/7/made",
        "https://www.legislation.gov.uk/ssi/2024/351/regulation/8/made",
        "https://www.legislation.gov.uk/ssi/2024/351/regulation/9/made",
        "https://www.legislation.gov.uk/ssi/2024/351/regulation/9",
        "https://www.legislation.gov.uk/ssi/2025/282/regulation/7/made",
        "https://www.legislation.gov.uk/ssi/2025/282/regulation/9/made",
        "https://www.legislation.gov.uk/ssi/2024/351/regulation/2A",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.social_security_scotland.pawhp
        country = person.household("country", period).decode_to_str()
        resident = p.active & (country == "SCOTLAND")
        pension_age = person("is_SP_age", period) | (
            not p.eligibility.state_pension_age_requirement
        )
        qualifies = resident & pension_age
        on_relevant_benefit = person("is_on_pawhp_relevant_benefit", period)
        meets_benefit_condition = on_relevant_benefit | (
            not p.eligibility.require_benefits
        )
        excluded = is_excluded_relevant_benefit_partner(
            person,
            period,
            qualifies,
            on_relevant_benefit,
            p.eligibility,
        )
        return qualifies & meets_benefit_condition & ~excluded
