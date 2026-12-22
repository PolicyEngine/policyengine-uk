from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_nhs_sales_first_half_share(Variable):
    value_type = float
    entity = Firm
    label = "Share of the year's branded medicines sales made in January to June"
    documentation = (
        "Share of the firm's net NHS sales of newer and older branded medicines "
        "in the calendar year made from 1 January to 30 June. The statutory "
        "scheme changes its payment percentages on 1 July in 2025 and 2026 (SI "
        "2018/345 reg 3(1) and (1AB)); its payment weights the percentage in "
        "force on 1 January and on 1 July by this share. Defaults to 0.5, sales "
        "spread evenly over the year. A share above 0 with newer sales means "
        "the firm paid the first-half percentage, which brings in the reduced "
        "second-half percentage of reg 3(1AB)."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "/1"
    default_value = 0.5
