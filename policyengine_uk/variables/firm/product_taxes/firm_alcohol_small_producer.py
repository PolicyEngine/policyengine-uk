from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_alcohol_small_producer(Variable):
    value_type = bool
    entity = Firm
    label = "Firm is an alcohol duty small producer"
    documentation = (
        "Whether the firm's alcoholic products below 8.5% are small "
        "producer alcoholic products (Finance (No. 2) Act 2023 s.55): "
        "produced on small production premises (including that the current "
        "year's estimated production does not exceed the small production "
        "limit, s.56(2)(b)), with less than half the alcohol produced under "
        "licence (s.56(6)), the products themselves not produced under "
        "licence (s.55(1)(c)), and not excluded by s.58. Production "
        "premises may be outside the United Kingdom (s.69(2)). Relief also "
        "needs firm_alcohol_production_hectolitres above 0. Defaults to "
        "false."
    )
    definition_period = YEAR
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/ukpga/2023/30/section/55",
        "https://www.legislation.gov.uk/ukpga/2023/30/section/56",
        "https://www.legislation.gov.uk/ukpga/2023/30/section/58",
        "https://www.legislation.gov.uk/ukpga/2023/30/section/69",
    )
