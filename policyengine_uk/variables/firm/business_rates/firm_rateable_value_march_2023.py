from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_rateable_value_march_2023(Variable):
    value_type = float
    entity = Firm
    label = "Rateable value of the firm's properties on 31 March 2023"
    documentation = (
        "The total rateable value, on 31 March 2023, of the non-domestic "
        "properties the firm occupies now: the last day before the 2023 "
        "revaluation took effect. It drives the 2023 transitional relief and "
        "small business schemes of England, Scotland and Wales, and, for later "
        "years, how the 2026 small business schemes treat a firm that was in "
        "the 2023 ones. 0, the default, means not given, or no value on "
        "that day: no transitional relief is worked out. With several "
        "properties, each is taken to have changed in the same proportion as "
        "the total. The firm is taken to have had its present use, occupation "
        "and charity status then."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/uksi/2022/1403/regulation/5",
        "https://www.legislation.gov.uk/ssi/2025/39/regulation/6",
        "https://www.legislation.gov.uk/wsi/2022/1350/regulation/3/made",
    ]
