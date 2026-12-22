from policyengine_uk.model_api import *


class firm_plr_authors_at_maximum(Variable):
    value_type = float
    entity = Firm
    label = "Public Lending Right authors at the maximum"
    documentation = (
        "The number of authors whose Public Lending Right payment in the "
        "year is at the maximum and goes to the firm. Where the firm holds "
        "only some of such an author's interests, enter its share of that "
        "author's loans as a fraction (for example 0.5): the law pays each "
        "interest that share of the maximum. Do not enter those loans in "
        "firm_plr_loans_below_maximum. Which authors are at the maximum "
        "depends on the rate, so enter the split again for each year; a "
        "reform of the rate or the maximum does not move it. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/uksi/1982/719/schedule/APPENDIX/paragraph/46"
    )
