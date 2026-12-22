from policyengine_uk.model_api import *


class firm_oia_student_numbers(Variable):
    value_type = float
    entity = Firm
    label = "Student numbers the OIA uses to band the provider's subscription"
    documentation = (
        "The provider's student numbers (HESA or HESES data) that set its "
        "OIA subscription band. An input, not a charge: the tier measure of "
        "gov.fees.office_of_the_independent_adjudicator_fo.core_subscription. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "person"
    reference = "https://www.oiahe.org.uk/about-us/our-scheme/our-subscriptions/"
