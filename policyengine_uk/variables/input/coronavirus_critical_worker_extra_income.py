from policyengine_uk.model_api import *


class coronavirus_critical_worker_extra_income(Variable):
    value_type = float
    entity = Person
    label = "Critical worker's extra income because of coronavirus"
    documentation = (
        "The part of this person's adjusted net income in 2020-21 that comes "
        "from work they did as a critical worker because of coronavirus, and "
        "that they would not otherwise have had. It is already part of the "
        "person's earnings, and adds nothing to them. A critical worker is one "
        "in a critical sector listed in the government's document of 16 June "
        "2020. Leave it at zero for anyone else. Tax-Free Childcare and "
        "England's working parent hours read it, for a person with adjusted "
        "net income over £100,000. Enter the extra within employment or "
        "self-employment earnings. Tax-Free Childcare subtracts exactly this "
        "amount and assumes no other income changed. For these exceptions "
        "each adult in the benefit unit counts unless explicitly excluded. "
        "Set is_claimant_or_partner to false for a grown child or other "
        "adult who is neither the claimant nor their partner."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2020/656/regulation/3/made",
        "https://www.legislation.gov.uk/uksi/2020/712/made",
    )
