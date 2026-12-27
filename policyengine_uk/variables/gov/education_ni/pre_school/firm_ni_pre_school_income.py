from policyengine_uk.model_api import *


class firm_ni_pre_school_income(Variable):
    value_type = float
    entity = Firm
    label = "Pre-school education programme funding received (Northern Ireland)"
    documentation = (
        "Department of Education funding the firm received in the year for "
        "funded part-time pre-school places in Northern Ireland. Formula: "
        "firm_ni_pre_school_part_time_pupils times £2,550 (from 1 September "
        "2024). Full-time places are not modelled: no rate was found. "
        "Revenue for a service sold to the state, not support: a term of "
        "the firm_public_service_income memo, which is in no total."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.education-ni.gov.uk/news/givan-announces-increase-funding-non-statutory-pre-school-providers"

    def formula(firm, period, parameters):
        rate = parameters(period).gov.education_ni.pre_school.part_time_rate
        return max_(firm("firm_ni_pre_school_part_time_pupils", period), 0) * rate
