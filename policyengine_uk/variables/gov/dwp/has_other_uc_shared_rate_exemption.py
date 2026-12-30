from policyengine_uk.model_api import *


class has_other_uc_shared_rate_exemption(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    default_value = False
    label = "Other Universal Credit exemption from the shared accommodation rate"
    documentation = (
        "Enter for each year the renter under 35 meets one of these tests for "
        "at least half of the time. The model applies the entry to the whole "
        "year. "
        "Assess the dates and evidence yourself. Joint claimants already avoid "
        "the shared rate. For a member of a couple claiming as single, only "
        "the claimant's entry counts. Disability and fostering are separate. "
        "The original exceptions apply from UC introduction (29 April 2013 "
        "in Great Britain, 27 September 2017 in Northern Ireland). "
        "Care: aged 18 to 24 and a regulation 8 care leaver before turning 18. "
        "Before 31 May 2021 the upper age was 21. Before 26 May 2016 the GB "
        "test required accommodation on the 16th birthday under section 20 "
        "of the Children Act 1989 or section 25 of the Children (Scotland) "
        "Act 1995. "
        "Hostels: aged at least 16 (25 before 31 May 2021), with at least "
        "three months in total, continuous or otherwise, in qualifying hostels "
        "for homeless people. During a stay the renter must have been offered "
        "and accepted services the Secretary of State or NI Department considers "
        "intended for rehabilitation or resettlement in the community. "
        "Risk management: active multi-agency management under section 325(2) "
        "of the Criminal Justice Act 2003 in England and Wales or section 10(1) "
        "of the Management of Offenders etc. (Scotland) Act 2005 in Scotland. "
        "Also in Scotland, where only incomplete commencement of (b) or (d), "
        "or of (e) for a convicted offender, prevents section 10(1) applying, "
        "the Secretary of State must consider the person may cause serious "
        "public harm (for (e), because of the offence). In NI use risk management "
        "under Part 3 of the Criminal Justice (Northern Ireland) Order 2008. "
        "From 1 October 2022 in both jurisdictions: domestic violence inflicted "
        "or threatened after turning 16 by a partner, former partner or relative, "
        "with official evidence of both consistent circumstances and contact "
        "with someone acting officially about an incident, or a competent "
        "authority's positive conclusive grounds determination of modern slavery. "
        "Housing Benefit has separate care rules, includes registered housing "
        "association landlords and overnight care, and requires age 25 for "
        "the offender exception. Use its own exemption input separately."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/29",
        "https://www.legislation.gov.uk/uksi/2016/543/regulation/3",
        "https://www.legislation.gov.uk/uksi/2021/546/regulation/3",
        "https://www.legislation.gov.uk/uksi/2022/942/regulation/3",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/28",
        "https://www.legislation.gov.uk/nisr/2021/118/regulation/3",
        "https://www.legislation.gov.uk/nisr/2022/211/regulation/3",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
    )
