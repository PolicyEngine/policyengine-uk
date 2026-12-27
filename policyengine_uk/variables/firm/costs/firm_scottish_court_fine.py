from policyengine_uk.model_api import *


class firm_scottish_court_fine(Variable):
    value_type = float
    entity = Firm
    label = "Fine imposed on the firm by a Scottish criminal court in the year"
    documentation = (
        "The total of the fines imposed on the firm in one set of criminal "
        "proceedings in Scotland in the year, for offences committed on or "
        "after 25 November 2019. The victim surcharge is set on it. A firm "
        "fined in more than one set of proceedings should be split, since "
        "the surcharge is set on each set separately. The fine itself is "
        "not modelled as a cost here. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2019/387/made"
