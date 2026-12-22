from policyengine_uk.model_api import *


class firm_plr_authors_at_maximum(Variable):
    value_type = float
    entity = Firm
    label = "Public Lending Right authors at the maximum"
    documentation = (
        "The authors whose whole Public Lending Right payment in the year "
        "is at the maximum and goes to the firm. Where the firm holds only "
        "part of an author's interests, enter the loans in "
        "firm_plr_loans_below_maximum instead. Which authors are at the "
        "maximum depends on the rate, so a reform of the rate or the "
        "maximum does not move this split. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/uksi/1982/719/schedule/APPENDIX/paragraph/46"
    )
