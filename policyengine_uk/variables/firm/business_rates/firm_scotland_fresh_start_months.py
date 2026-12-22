from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_scotland_fresh_start_months(Variable):
    value_type = int
    entity = Firm
    label = "Months of the year in Scottish Fresh Start relief"
    documentation = (
        "Months of the year (0 to 12) in which the firm's Scottish property "
        "is in its 12 months of Fresh Start relief: re-occupied after at "
        "least six months continuously empty (SSI 2026/68 reg 7). The "
        "excluded uses (payday lending, advertisements, car parks, betting "
        "shops, unlicensed short-term lets and most shootings) get none, so "
        "leave this at 0 for them. Default 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    reference = (
        "https://www.legislation.gov.uk/ssi/2026/68/made",
        "https://www.gov.scot/publications/local-government-finance-circular-7-2026-non-domestic-rates-relief-guidance/pages/non-domestic-rates-relief-information-for-scottish-local-authorities/",
    )
