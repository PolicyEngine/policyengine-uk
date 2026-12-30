from policyengine_uk.model_api import *


class is_hospital_patient_for_over_52_weeks(Variable):
    value_type = bool
    entity = Person
    label = "Hospital patient for more than 52 weeks"
    documentation = (
        "Whether this person is listed in the household but is away as an "
        "in-patient in a hospital or similar institution, and has been away "
        "for one unbroken stay of more than 52 weeks. Enter true only for a year "
        "in which more than half of the benefit weeks come after that point. For "
        "a couple who are both away, count only the weeks when both have passed "
        "it. For separate stays see "
        "hospital_linked_stays_exceed_52_weeks. Universal Credit considers "
        "each absence separately. Set this for a non-dependant, such as an "
        "adult son or daughter. "
        "It does nothing in a claim for the claimant, the partner or a child "
        "or young person of theirs. Each benefit has its own test of who that "
        "is: someone of 18 who has left school can be a young person for "
        "Housing Benefit but a non-dependant for Universal Credit, and a "
        "pensioner can apply for Council Tax Reduction alone, so that the son "
        "in the same benefit unit is a non-dependant there. "
        "No benefit is reduced for this "
        "person as a non-dependant: Housing Benefit, Pension Credit housing "
        "costs, the national Council Tax "
        "Reduction schemes and the local schemes in the model (Kingston upon "
        "Thames, Merton, Newham, Oxford and Westminster) make no deduction, "
        "and Universal Credit takes no housing cost contribution. A child "
        "under five who is such a patient no longer exempts their parent from "
        "that contribution, unless another child under five is at home. A "
        "partner "
        "who stays at home is still a non-dependant, and the income band for "
        "their deduction still goes by the couple's joint income. The person "
        "also has no bedroom in the Housing Benefit and Universal Credit size "
        "criteria, because they no longer live in the home. If they were the "
        "only non-dependant of a single renter under 35, the renter has the "
        "shared accommodation rate unless an exception applies. The severe "
        "disability condition for that exception in Housing Benefit "
        "(housing_benefit_severe_disability_premium_applies) leaves them out "
        "too, and so do the severe disability premiums of Housing Benefit, "
        "Council Tax Reduction and income-related Employment and Support "
        "Allowance and the severe disability addition of Pension Credit. "
        "The value holds for the whole year, and for later years until "
        "another is entered. Any income entered for the person still counts "
        "in household income. It is false unless supplied."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/7",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/74",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/55",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/72",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/53",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/11",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/8",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/3",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/5",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/48",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/90",
    )
