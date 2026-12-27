from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_tour_operators_margin_scheme_margin(Variable):
    label = "Total margin under the tour operators' margin scheme"
    documentation = (
        "firm_tour_operators_margin_scheme_sales less the bought-in costs "
        "of travel enjoyed in and outside the UK (VAT Notice 709/5 section "
        "9, steps 10 and 11), including VAT. It can be negative."
    )
    entity = Firm
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = "https://www.gov.uk/government/publications/vat-notice-7095-tour-operators-margin-scheme/vat-notice-7095-tour-operators-margin-scheme"

    def formula(firm, period, parameters):
        sales = max_(firm("firm_tour_operators_margin_scheme_sales", period), 0)
        uk = max_(firm("firm_tour_operators_margin_scheme_uk_costs", period), 0)
        non_uk = max_(firm("firm_tour_operators_margin_scheme_non_uk_costs", period), 0)
        return sales - uk - non_uk
