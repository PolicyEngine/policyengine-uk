from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_woodland_creation_planning_grant_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Woodland Creation Planning Grant received by the firm"
    documentation = (
        "Woodland Creation Planning Grant, which the Forestry Commission pays "
        "from Exchequer funds towards planning new woodland in England. "
        "Formula, with all parameters under "
        "gov.defra.woodland_creation_planning_grant: if the paid area "
        "(firm_woodland_creation_planning_grant_hectares) is at least "
        "minimum_woodland_area, stage_1_payment plus a Stage 2 payment of "
        "stage_2_rate_per_hectare times the paid area less stage_1_payment, "
        "but at least stage_2_minimum_payment, with the total capped at "
        "cap_per_project; otherwise 0. It takes one project, with both "
        "stages paid in the same year. Model years before 2024 give 0: the "
        "rates before the 8 December 2023 update have no verified published rate "
        "(not modelled). The guidance gives no end date, so later years carry "
        "the rates forward, not a forecast. Not modelled: the supplementary payments for "
        "specialist surveys, several projects in one year, and stages paid "
        "in different years. The grant is not netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.gov.uk/guidance/woodland-creation-planning-grant"

    def formula(firm, period, parameters):
        p = parameters(period).gov.defra.woodland_creation_planning_grant
        hectares = max_(
            firm("firm_woodland_creation_planning_grant_hectares", period), 0
        )
        stage_2 = max_(
            p.stage_2_rate_per_hectare * hectares - p.stage_1_payment,
            p.stage_2_minimum_payment,
        )
        total = min_(p.stage_1_payment + stage_2, p.cap_per_project)
        return where(hectares >= p.minimum_woodland_area, total, 0)
