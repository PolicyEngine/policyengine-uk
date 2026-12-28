from policyengine_uk.model_api import *


class state_pension_weeks_deferred(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    default_value = 0
    label = "Qualifying weeks of State Pension deferral"
    documentation = (
        "Whole qualifying weeks for a higher regular pension at claim. "
        "Leave at zero if state_pension_reported is the total in payment, as "
        "in a survey, or if you don't know what it includes: the model then "
        "pays the reported amount. Enter weeks only if it is the pension "
        "before the increase. It must then hold only basic, additional or new "
        "State Pension, and any age addition. If the pension "
        "includes graduated retirement benefit or a Category D balance, or "
        "its rate changed during deferral other than by annual uprating, "
        "enter the total in payment and zero weeks. "
        "Do the same where part of the deferral was before 6 April 2005, for "
        "which the model has no rate of its own in later years. "
        "Exclude non-counting days such as days on Pension Credit, Universal "
        "Credit or Carer's Allowance. For a new pension, a part week that "
        "remains counts as a whole week. For a Category A or B pension, six "
        "days other than Sundays make a week and a part week doesn't count. "
        "Weeks carry forward until you enter 0 for a later year. After 52 "
        "weeks in 2026, enter 0 weeks for a 2027 total of £13,670.65 that "
        "includes the increase. Omitting weeks gives £14,460.53. "
        "In a year in which you enter weeks for one person, enter them for "
        "everybody: a person left out has zero weeks. "
        "A direct state_pension input overrides the calculated total."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2015/173/regulation/11",
        "https://www.legislation.gov.uk/uksi/2015/173/regulation/12",
        "https://www.legislation.gov.uk/uksi/1979/642/regulation/4",
    )
