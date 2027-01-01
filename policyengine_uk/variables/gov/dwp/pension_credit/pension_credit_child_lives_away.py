from policyengine_uk.model_api import *


class pension_credit_child_lives_away(Variable):
    label = "Child living away outside Pension Credit responsibility"
    documentation = (
        "Enter for a child or qualifying young person for whom the claimant "
        "is not responsible this year under Schedule IIA, for example a child "
        "living abroad for a year. Exclude permitted temporary absences. "
        "Within Great Britain the limit is normally 52 weeks. "
        "The usual overseas limit is four weeks, extended to eight weeks "
        "for certain bereavements or 26 weeks for certain medical cases. "
        "Include expected absences over the applicable limit. Leave it out "
        "if the child is outside responsibility for less than half of the year."
    )
    entity = Person
    definition_period = YEAR
    value_type = bool
    reference = "https://www.legislation.gov.uk/uksi/2002/1792/schedule/IIA"
