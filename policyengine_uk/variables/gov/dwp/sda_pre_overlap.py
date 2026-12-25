from policyengine_uk.model_api import *


class sda_pre_overlap(Variable):
    value_type = float
    entity = Person
    label = "Severe Disablement Allowance before overlapping benefits"
    documentation = (
        "The full award of a person who reports Severe Disablement Allowance, "
        "before the overlapping benefits rules reduce it. A person keeps "
        "entitlement where another benefit reduces the payment to nil "
        "(regulation 16 of the Social Security (Overlapping Benefits) "
        "Regulations 1979). The model gives every recipient the highest "
        "age-related addition, because no input records the age at which "
        "incapacity began."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/4/schedule/4",
        "https://www.legislation.gov.uk/uksi/1979/597/regulation/16",
    )

    def formula(person, period, parameters):
        reported = person("sda_reported", period) > 0
        return reported * parameters(period).gov.dwp.sda.maximum * WEEKS_IN_YEAR
