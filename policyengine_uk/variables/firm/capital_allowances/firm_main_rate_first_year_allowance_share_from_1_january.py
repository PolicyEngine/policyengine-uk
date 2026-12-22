from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_main_rate_first_year_allowance_share_from_1_january(Variable):
    value_type = float
    entity = Firm
    label = "Share of the firm's new main-rate spend incurred from 1 January"
    documentation = (
        "Of the year's new main-rate plant and machinery spend that full "
        "expensing does not cover "
        "(firm_main_pool_new_expenditure_after_full_expensing), the share "
        "incurred from 1 January to 31 March. The main-rate first-year "
        "allowance started on 1 January 2026 and is announced to rise on 1 "
        "January 2027, so the share matters in 2025-26 and 2026-27. Values "
        "outside 0 to 1 are clipped. The default of 90/365 spreads the spend "
        "evenly over the year: 90 of its 365 days fall from 1 January to 31 "
        "March."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 90 / 365
    unit = "/1"
    reference = "https://www.legislation.gov.uk/ukpga/2001/2/section/45U"
