from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_flat_rate_30_day_income_over_limit(Variable):
    label = "Income expected in the next 30 days alone is over the VAT flat rate scheme leaving limit"
    documentation = (
        "Whether, at some time in the year, there were reasonable grounds "
        "to believe that the firm's income including VAT in the following "
        "30 days alone would be more than £230,000, so that it ceases to be "
        "eligible for the flat rate scheme from the start of those 30 days "
        "(reg 55M(1)(b); VAT Notice 733 section 12.2). The model has no "
        "monthly data, so it cannot test this itself. Where true, the firm "
        "is not eligible (firm_flat_rate_scheme_eligible); set "
        "firm_flat_rate_share_of_year_before_leaving to the share of its "
        "turnover before those 30 days. Defaults to false."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = bool
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/uksi/1995/2518/regulation/55M",
        "https://www.gov.uk/guidance/flat-rate-scheme-for-small-businesses-vat-notice-733--2",
    )
