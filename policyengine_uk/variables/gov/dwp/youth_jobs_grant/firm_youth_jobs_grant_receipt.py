from policyengine_uk.model_api import *


class firm_youth_jobs_grant_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Youth Jobs Grant received"
    documentation = (
        "The Youth Jobs Grant the firm received in the year for hiring "
        "young people out of work and on Universal Credit (Great Britain, "
        "from 30 June 2026). Formula: "
        "firm_youth_jobs_grant_first_instalments times £1,800 plus "
        "firm_youth_jobs_grant_second_instalments times £1,200. The cap on "
        "funded employees applies at any one time, not to a year's count, "
        "so it is not modelled; nor is the £25m group cap. Exchequer "
        "support: a term of firm_exchequer_support_received. It is not "
        "netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.gov.uk/government/publications/youth-jobs-grant/youth-jobs-grant-grant-guidance"

    def formula(firm, period, parameters):
        p = parameters(period).gov.dwp.youth_jobs_grant
        first = max_(firm("firm_youth_jobs_grant_first_instalments", period), 0)
        second = max_(firm("firm_youth_jobs_grant_second_instalments", period), 0)
        return first * p.first_instalment + second * p.second_instalment
