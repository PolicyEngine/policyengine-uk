from policyengine_uk.model_api import *


class firm_citb_grant_receipt(Variable):
    value_type = float
    entity = Firm
    label = "CITB grants received"
    documentation = (
        "Grants the firm received in the year from the Construction "
        "Industry Training Board, paid from the CITB levy. Formula: "
        "attendance years times £2,500, plus achievements of 12 months or "
        "more times £3,500, plus shorter achievements times £600, plus "
        "interior systems apprentices times £2,000, plus short "
        "qualifications times £600, plus firm_citb_other_grants_receipt. "
        "Rates are as read on CITB's pages on 22 December 2026, which do "
        "not date the apprenticeship rates. Levy-funded support: a term of "
        "firm_levy_funded_support_received, recorded gross with no netting "
        "against the CITB levy the firm pays."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.citb.co.uk/funding-support/grants/apprenticeship-grants"

    def formula(firm, period, parameters):
        p = parameters(period).gov.citb_grants
        return (
            max_(firm("firm_citb_apprentice_attendance_years", period), 0)
            * p.apprentice_attendance
            + max_(firm("firm_citb_apprentice_achievements", period), 0)
            * p.apprentice_achievement
            + max_(firm("firm_citb_short_apprentice_achievements", period), 0)
            * p.apprentice_achievement_short
            + max_(firm("firm_citb_interior_systems_apprentices", period), 0)
            * p.interior_systems_uplift
            + max_(firm("firm_citb_short_qualifications", period), 0)
            * p.short_qualification
            + max_(firm("firm_citb_other_grants_receipt", period), 0)
        )
