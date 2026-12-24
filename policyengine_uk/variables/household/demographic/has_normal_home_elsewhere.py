from policyengine_uk.model_api import *


class has_normal_home_elsewhere(Variable):
    value_type = bool
    entity = Person
    label = "Normal home is somewhere else"
    documentation = (
        "Whether this person is listed in the household but has their normal "
        "home somewhere else, such as a grown-up child who stays during the "
        "working week and keeps a home of their own. Set it for a "
        "non-dependant. If a child stays with them, enter the visitor and the "
        "child as a family of their own and set it for both, or leave the "
        "child out of the household. It does nothing for the claimant or "
        "partner of a family liable for the rent, or for anyone under 18 or "
        "any qualifying young person entered in that family: the model takes "
        "them to be the renter's own child. For a hospital "
        "patient use is_hospital_patient_for_over_52_weeks, and for someone "
        "away on armed forces operations use "
        "is_away_on_armed_forces_operations. No benefit is reduced for this "
        "person as a non-dependant: Housing Benefit, the national Council Tax "
        "Reduction schemes and the local schemes in the model (Kingston upon "
        "Thames, Merton, Newham, Oxford and Westminster) make no deduction, "
        "and Universal Credit takes no housing cost contribution. A partner "
        "who does live there is still a non-dependant, and the income band for "
        "their deduction still goes by the couple's joint income. The person "
        "also has no bedroom in the Housing Benefit and Universal Credit size "
        "criteria, which count people who live there as their home. For "
        "Housing Benefit they still reside with a single claimant under 35 "
        "in self-contained accommodation, who keeps the one-bedroom rate; "
        "one in shared accommodation has the shared rate either way. In "
        "Universal Credit they are not a "
        "non-dependant, so such a renter with no one else at home gets the "
        "shared accommodation rate unless one of its exceptions applies. The "
        "severe disability premiums and "
        "additions still count them as a resident. The value holds for the "
        "whole year. Any income entered for the person still counts in "
        "household income. It is false unless supplied."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/74",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/55",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/72",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/53",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/28",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/8",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/3",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/5",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/48",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/90",
    )
