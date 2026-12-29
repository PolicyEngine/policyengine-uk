from policyengine_uk.model_api import *


class is_uc_care_leaver(Variable):
    value_type = bool
    entity = Person
    label = "Care leaver for Universal Credit"
    documentation = (
        "Whether this person meets Universal Credit's care leaver test for the "
        "shared accommodation rate (UC Regs 2013 Sch 4 para 29(2); Northern "
        "Ireland: SR 2016/216 Sch 4 para 28(2)). The test changed on 26 May "
        "2016 (SI 2016/543). From that date, enter true if they were a care "
        "leaver as regulation 8 defines it before they turned 18: broadly, "
        "looked after by a local authority for at least three months since "
        "they were 14, and for some time after they turned 16. In Scotland, "
        "time placed with a member of their family does not count towards the "
        "three months. Before that "
        "date, enter true if on their 16th birthday they were living in "
        "accommodation that a local authority provided under section 20 of the "
        "Children Act 1989 or, in Scotland, section 25 of the Children "
        "(Scotland) Act 1995. So use the birthday test for 2015-16 and earlier "
        "years, and regulation 8 from 2016-17, most of which came after the "
        "change. An answer carries forward to later years, so if you enter one "
        "for 2015-16 or earlier, answer again for 2016-17. Do not count age: "
        "is_lha_shared_accommodation_rate_specified_renter tests it. Housing "
        "Benefit's definition is wider and has its own input, "
        "is_housing_benefit_care_leaver. The certified datasets do not record "
        "care leavers, so there this is false for everyone and population "
        "results leave the exception out. It is also separate from "
        "maintenance_loan_care_leaver, "
        "bursary_fund_16_to_19_in_care_or_care_leaver and "
        "is_excluded_from_benefits_under_leaving_care_act: setting one does "
        "not set the others."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/8",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/29",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/29/2016-05-25",
        "https://www.legislation.gov.uk/uksi/2016/543/made",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/8",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/28",
    )
