from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_n_residential_purchases(Variable):
    value_type = int
    entity = Firm
    label = "Number of dwelling purchases by the firm at the ordinary rates"
    documentation = (
        "How many purchases firm_residential_consideration covers. The bands "
        "and minimums apply to each purchase, so the consideration is split "
        "equally between them. Count transactions, not dwellings, and linked "
        "purchases as one. The exception is a purchase of two to five dwellings "
        "(in Wales, two or more) with multiple dwellings relief (repealed for Stamp Duty Land Tax from "
        "1 June 2024; still available in Scotland and Wales): count its "
        "dwellings, as the relief taxes the average price. The £40,000 minimum "
        "is tested on the average purchase: outside Scotland the law tests each "
        "dwelling, so two dwellings below it bought together owe nothing but "
        "are charged here. Flat rate purchases are not counted. Defaults to 1; "
        "a value below 1 counts as 1."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 1
