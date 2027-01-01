from policyengine_uk.model_api import *


class uc_is_in_pregnancy_or_post_confinement_period(Variable):
    value_type = bool
    entity = Person
    label = "Pregnant within 11 weeks of the expected week of confinement, or within 15 weeks after it, for Universal Credit"
    documentation = (
        'Whether the claimant "is pregnant and it is 11 weeks or less before '
        "her expected week of confinement, or was pregnant and it is 15 weeks "
        'or less since the date of her confinement". Such a claimant is '
        "subject to no work-related requirements. An input: the model has no "
        "pregnancy data. "
        "Enter it for each year it applies. Only 2020-21 and 2021-22 "
        "retain the previous behaviour of carrying an earlier entry forward. "
        "In any other year left blank she is not exempt on this ground, except "
        "in a couple with a child under 13 while the nomination is unknown "
        "and no reform answers for that year. A nomination can be entered "
        "or inferred from adoption or responsible foster parenthood as "
        "described in `uc_is_responsible_carer`. Otherwise she may be the child's "
        "responsible carer, who has no minimum income floor, or a lower one. "
        "Enter the child too."
    )
    reference = "https://www.legislation.gov.uk/uksi/2013/376/regulation/89"
    definition_period = YEAR
    default_value = False
