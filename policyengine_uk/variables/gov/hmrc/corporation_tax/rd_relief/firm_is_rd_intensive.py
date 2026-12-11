from policyengine_uk.model_api import *


class firm_is_rd_intensive(Variable):
    value_type = bool
    entity = Firm
    label = "Firm is R&D intensive"
    documentation = (
        "Whether the firm is treated as R&D intensive: it meets the R&D "
        "intensity condition in the year, or, from April 2024, it is in the "
        "grace period after a year for which it met the condition and "
        "claimed (section 1044(2A) of the Corporation Tax Act 2009)."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1044",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1045ZA",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.corporation_tax.rd_relief
        meets_condition = firm("firm_meets_rd_intensity_condition", period)
        if not p.merged_scheme_in_effect:
            return meets_condition
        return meets_condition | firm("firm_rd_intensity_grace_period", period)
