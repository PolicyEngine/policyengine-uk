from policyengine_uk.model_api import *
from policyengine_uk.utils.winter_heating import is_on_relevant_benefit


class is_on_pawhp_relevant_benefit(Variable):
    value_type = bool
    entity = Person
    label = "On a relevant benefit for the Pension Age Winter Heating Payment"
    documentation = (
        "Whether annual benefit inputs indicate receipt of a relevant benefit "
        "for Pension Age Winter Heating Payment. The model reads the benefits "
        "listed in gov.social_security_scotland.pawhp.eligibility.relevant_benefits. "
        "For the 2024 qualifying week it also counts a tax credit award of "
        "at least £26. The model treats both partners as on a relevant "
        "benefit when either qualifies. This follows the partner rule in "
        "regulation 7(2) as made for 2024, regulation 10(8) for the 2025 "
        "payment amount, and regulation 2A from April 2026. It counts a "
        "non-dependant's relevant benefit only for that person."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ssi/2024/351/regulation/2",
        "https://www.legislation.gov.uk/ssi/2024/351/regulation/2/made",
        "https://www.legislation.gov.uk/ssi/2024/351/regulation/2A",
        "https://www.legislation.gov.uk/ssi/2024/351/regulation/7/made",
        "https://www.legislation.gov.uk/ssi/2025/282/regulation/9/made",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.social_security_scotland.pawhp.eligibility
        return is_on_relevant_benefit(person, period, p)
