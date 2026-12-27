from policyengine_uk.model_api import *


class young_carer_grant_care_weeks(Variable):
    value_type = int
    default_value = 13
    entity = Person
    definition_period = YEAR
    label = "Weeks of qualifying care for Young Carer Grant"
    documentation = (
        "Weeks with qualifying care in the 13 weeks before application. "
        "Assume regular care throughout if unknown. Enter care_hours as the "
        "average across all 13 weeks, including weeks without care. Left out, "
        "it stands for care in all 13 weeks, all year round. For a carer who "
        "gave all the hours in nine weeks, enter 9: no grant is paid below 10."
    )
    reference = "https://www.legislation.gov.uk/ssi/2019/324/regulation/5"
