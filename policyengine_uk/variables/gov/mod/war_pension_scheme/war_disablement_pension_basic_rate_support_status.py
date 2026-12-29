import numpy as np

from policyengine_uk.model_api import *


class WarDisablementPensionBasicRateSupportStatus(Enum):
    UNSUPPORTED_YEAR = "Outside the supported model year"
    UNKNOWN_ROUTE = "Article 6 route not supplied"
    INVALID_ROUTE = "Invalid Article 6 route code"
    OUTSIDE_ARTICLE6 = "Explicitly outside the Article 6 route"
    UNKNOWN_RANK_GROUP = "Statutory rank group not supplied"
    INVALID_RANK_GROUP = "Invalid statutory rank group"
    UNKNOWN_ASSESSMENT = "Certified assessment not supplied"
    INVALID_ASSESSMENT = "Invalid certified assessment"
    BELOW_PENSION_ASSESSMENT = "Assessment below the supported basic pension bands"
    SUPPORTED_WEEKLY = "Supported native weekly basic rate"
    SUPPORTED_YEARLY = "Supported native yearly basic rate"


class war_disablement_pension_basic_rate_support_status(Variable):
    value_type = Enum
    possible_values = WarDisablementPensionBasicRateSupportStatus
    default_value = WarDisablementPensionBasicRateSupportStatus.UNSUPPORTED_YEAR
    entity = Person
    label = "War Disablement Pension basic rate support status"
    documentation = (
        "Support for the optional Article 6 scheduled basic rate component. "
        "Model year 2026 is a fiscal-year rate snapshot, not a payment history. "
        "Unknown and invalid facts remain distinct from an explicitly excluded "
        "route. An assessment below the supported pension bands is not a "
        "decision on a gratuity or final entitlement."
    )
    definition_period = YEAR
    quantity_type = STOCK
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/606/article/6",
        "https://www.legislation.gov.uk/uksi/2006/606/article/42",
        "https://www.legislation.gov.uk/uksi/2026/101/schedule/1/made",
    )

    def formula_2026(person, period, parameters):
        route = person("war_disablement_pension_article6_route", period)
        group = person("war_disablement_pension_assessed_rank_group", period)
        assessment = person(
            "war_disablement_pension_certified_disablement_percent", period
        )
        p = parameters(period).gov.mod.war_pension_scheme.basic
        weekly_group = np.isin(group, p.weekly_rank_groups)
        yearly_group = np.isin(group, p.yearly_rank_groups)
        whole_assessment = np.isfinite(assessment) & (
            assessment == np.floor(assessment)
        )
        below_pension_bands = (
            whole_assessment & (assessment >= 0) & (assessment < p.assessment_bands[0])
        )
        listed_assessment = np.isin(assessment, p.assessment_bands)
        status = WarDisablementPensionBasicRateSupportStatus
        return select(
            [
                route == -1,
                ~np.isin(route, [0, 1]),
                route == 0,
                group == -1,
                ~(weekly_group | yearly_group),
                assessment == -1,
                ~(listed_assessment | below_pension_bands),
                below_pension_bands,
                weekly_group,
            ],
            [
                status.UNKNOWN_ROUTE,
                status.INVALID_ROUTE,
                status.OUTSIDE_ARTICLE6,
                status.UNKNOWN_RANK_GROUP,
                status.INVALID_RANK_GROUP,
                status.UNKNOWN_ASSESSMENT,
                status.INVALID_ASSESSMENT,
                status.BELOW_PENSION_ASSESSMENT,
                status.SUPPORTED_WEEKLY,
            ],
            default=status.SUPPORTED_YEARLY,
        )

    def formula_2027(person, period, parameters):
        # This is a software support boundary, not the scheme's legal end.
        return person.filled_array(
            WarDisablementPensionBasicRateSupportStatus.UNSUPPORTED_YEAR
        )
