from policyengine_uk.model_api import *


class is_away_on_armed_forces_operations(Variable):
    value_type = bool
    entity = Person
    label = "Away from home on armed forces operations"
    documentation = (
        "Whether this person is a member of the regular or reserve forces "
        "who is away from the renter's home on operations. Set it only for "
        "a son, daughter, step-son or step-daughter of the claimant or "
        "partner who was their non-dependant before leaving and intends to "
        "return to live with them; the size criteria have no such rule for "
        "any other non-dependant. List the person as a member of the "
        "household they will return to: the Housing Benefit and Universal "
        "Credit size criteria count everyone listed, so the claimant keeps "
        "the person's bedroom. While the person is away there is no "
        "deduction for them as a non-dependant in Housing Benefit (from 20 "
        "February 2017 in Northern Ireland), Universal Credit, the England "
        "pension-age Council Tax Reduction scheme or the Scottish schemes. "
        "The Welsh schemes have no such rule, and the model does not apply "
        "one in English councils' working-age schemes. The value holds for "
        "the whole year. The person's earnings still count in household "
        "income. It is false unless supplied."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/74",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/55",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/72",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/11",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/16",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/8",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/48",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/90",
    )
