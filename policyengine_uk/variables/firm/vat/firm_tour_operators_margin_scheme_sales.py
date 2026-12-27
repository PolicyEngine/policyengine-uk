from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_tour_operators_margin_scheme_sales(Variable):
    label = "Sales under the tour operators' margin scheme"
    documentation = (
        "The selling prices, including VAT, of the firm's margin scheme "
        "supplies in the year: travel services, such as accommodation, "
        "passenger transport and trips, that it bought in and resupplies "
        "as principal (VATA 1994 s.53; Value Added Tax (Tour Operators) "
        "Order 1987; VAT Notice 709/5 section 9, step 1). VAT is due only on "
        "the UK part of the margin (firm_tour_operators_margin_scheme_vat). "
        "Supply these sales apart from the firm's other supplies. Leave out "
        "in-house supplies, which are taxed under the normal rules (enter "
        "them as ordinary supplies), and from 2 January 2026 transport by "
        "private hire vehicle or taxi not supplied with accommodation or "
        "bus, coach, train, ship or air travel, which is outside the scheme "
        "(s.53(3A), Finance Act 2026 s.82). The share of the margin taken "
        "for mixed packages with in-house parts is not modelled. Defaults "
        "to 0; negative values are read as 0."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1994/23/section/53",
        "https://www.gov.uk/government/publications/vat-notice-7095-tour-operators-margin-scheme/vat-notice-7095-tour-operators-margin-scheme",
    )
