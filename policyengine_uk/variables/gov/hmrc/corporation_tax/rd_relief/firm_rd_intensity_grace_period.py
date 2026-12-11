from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_rd_intensity_grace_period(Variable):
    value_type = bool
    entity = Firm
    label = "Firm is in the R&D intensity grace period"
    documentation = (
        "Whether the firm obtained SME R&D relief for the previous year "
        "having met the R&D intensity condition in that year, so that from "
        "April 2024 it can claim again without meeting the condition "
        "(section 1044(2A)(b) of the Corporation Tax Act 2009). Supply it "
        "where only one year of data is available. Otherwise the formula "
        "looks at the firm's inputs for the previous year, and is false "
        "where there are none. It assumes the firm claimed whenever it could "
        "and that both accounting periods last 12 months. It reads the "
        "previous year's own intensity, so one grace period cannot lead to "
        "another. The previous year 2023-24 needs no loss, as HMRC's manual asks "
        "only for a valid claim and the intensity condition; paragraph 20(a) "
        "read with 21(1)(a) of Schedule 1 to the Finance Act 2024 could be "
        "read to need a surrenderable loss too. Supply false to take that "
        "view."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1044",
        "https://www.legislation.gov.uk/ukpga/2024/3/schedule/1/paragraph/20",
        "https://www.gov.uk/hmrc-internal-manuals/corporate-intangibles-research-and-development-manual/cird123000",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.corporation_tax.rd_relief
        if not p.merged_scheme_in_effect:
            return np.zeros(firm.count, dtype=bool)
        last_year = period.last_year
        return firm("firm_meets_rd_intensity_condition", last_year) & firm(
            "firm_meets_rd_sme_relief_other_conditions", last_year
        )
