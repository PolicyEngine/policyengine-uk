from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_meets_rd_intensity_condition(Variable):
    value_type = bool
    entity = Firm
    label = "Firm meets the R&D intensity condition"
    documentation = (
        "Whether the R&D intensity of the firm and its connected companies "
        "meets the threshold in the year itself (section 1045ZA of the "
        "Corporation Tax Act 2009): 40% in 2023-24 and 30% from April 2024."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1045ZA",
        "https://www.legislation.gov.uk/ukpga/2024/3/schedule/1/paragraph/21",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.corporation_tax.rd_relief.sme
        return firm("firm_rd_intensity", period) >= p.intensity_threshold
