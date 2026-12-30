from policyengine_uk.model_api import *
from policyengine_uk.utils.overlapping_benefits import total_above_nil


class carer_support_payment_overlapping_benefits(Variable):
    value_type = float
    entity = Person
    label = "Benefits that overlap with Carer Support Payment"
    documentation = (
        "Overlapping benefits by which regulation 16(2) of the Carer's "
        "Assistance (Carer Support Payment) (Scotland) Regulations 2023 "
        "reduces Carer Support Payment. For full-year overlaps the model "
        "deducts Severe Disablement Allowance as paid. For partial spells "
        "it retains the full entitlement as a proxy for weeks outside the "
        "other award."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2023/302/regulation/16"

    def formula(person, period, parameters):
        if period.start.year < 2023:
            return person.empty_array()
        benefits = parameters(
            period
        ).gov.social_security_scotland.carer_support_payment.overlapping_benefits
        overlap = total_above_nil(person, period, benefits)
        if "sda_pre_overlap" not in benefits:
            return overlap
        # Reg 16(2) deducts what is paid. Where another benefit reduces
        # SDA, counting the gross entitlement would deduct it twice.
        # Keep the weekly proxy for partial spells: SDA may be paid only
        # in the weeks outside the other benefit (notably a war pension).
        gross = max_(person("sda_pre_overlap", period), 0)
        full_year = person("sda_overlapping_benefit_weeks", period) == WEEKS_IN_YEAR
        full_year = full_year & (
            (person("war_widows_pension", period) <= 0)
            | (person("war_widows_pension_weeks", period) == WEEKS_IN_YEAR)
        )
        applies = (gross > 0) & full_year
        if not applies.any():
            return overlap
        paid = max_(person("sda", period), 0)
        return where(applies & (paid < gross), overlap - gross + paid, overlap)
