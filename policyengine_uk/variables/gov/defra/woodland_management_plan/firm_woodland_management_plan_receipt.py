from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_woodland_management_plan_receipt(Variable):
    value_type = float
    entity = Firm
    label = "PA3 woodland management plan grant received by the firm"
    documentation = (
        "PA3 woodland management plan grant, a one-off payment the Rural "
        "Payments Agency makes from Exchequer funds for a 10-year woodland "
        "management plan in England. Formula, with all parameters under "
        "gov.defra.woodland_management_plan: if the woodland "
        "(firm_woodland_management_plan_hectares) is at least "
        "minimum_woodland_area, flat_payment, plus middle_rate_per_hectare "
        "for each hectare above flat_payment_hectares up to "
        "middle_band_top_hectares, plus upper_rate_per_hectare for each "
        "hectare above that; otherwise 0. It takes one plan in the year. "
        "Model years before 2025 give 0: rates before 5 December 2024 are "
        "not on the page (not modelled). No end date is given, so later years "
        "carry the rates forward, not a forecast. The grant is not netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.gov.uk/government/publications/pa3-woodland-management-plan-2026/applicants-guide-pa3-woodland-management-plan-2026"

    def formula(firm, period, parameters):
        p = parameters(period).gov.defra.woodland_management_plan
        hectares = max_(firm("firm_woodland_management_plan_hectares", period), 0)
        middle_hectares = clip(
            hectares - p.flat_payment_hectares,
            0,
            p.middle_band_top_hectares - p.flat_payment_hectares,
        )
        upper_hectares = max_(hectares - p.middle_band_top_hectares, 0)
        payment = (
            p.flat_payment
            + p.middle_rate_per_hectare * middle_hectares
            + p.upper_rate_per_hectare * upper_hectares
        )
        return where(hectares >= p.minimum_woodland_area, payment, 0)
