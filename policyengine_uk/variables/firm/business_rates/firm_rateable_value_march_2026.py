from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_rateable_value_march_2026(Variable):
    value_type = float
    entity = Firm
    label = "Rateable value of the firm's properties on 31 March 2026"
    documentation = (
        "The total rateable value, on 31 March 2026, of the non-domestic "
        "properties the firm occupies now: the last day before the 2026 "
        "revaluation took effect. It drives the 2026 transitional relief and "
        "small business schemes of England, Scotland and Wales, and the 1p "
        "Transitional Relief Supplement in England. 0, the default, means the "
        "property had no rateable value on that day (a property first listed "
        "later, SI 2026/81 reg 5(2)): no transitional relief, no small "
        "business scheme and no supplement. A property that was on the list "
        "must be given its value, even if unchanged, or its English bill from "
        "2026-27 leaves out the 1p supplement. With several "
        "properties, each is taken to have changed in the same proportion as "
        "the total. The firm is taken to have had its present use, occupation "
        "and charity status then."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/uksi/2026/81/regulation/5",
        "https://www.legislation.gov.uk/ssi/2026/70/regulation/6",
        "https://www.legislation.gov.uk/wsi/2025/1371/regulation/3/made",
    ]
