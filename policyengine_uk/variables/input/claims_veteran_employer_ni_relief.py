from policyengine_uk.model_api import *


class claims_veteran_employer_ni_relief(Variable):
    value_type = bool
    default_value = False
    entity = Person
    definition_period = YEAR
    label = "Employer claims NI relief for veterans"
    documentation = (
        "Answer yes if the employer claims relief for this year's pay in this "
        "civilian job. The employee served at least one day in the regular "
        "forces and the pay falls within one year from the first day of "
        "civilian employment since last leaving those forces. Changing jobs "
        "does not restart the year. Covers 2021-22 to 2027-28."
    )
    reference = [
        "https://www.legislation.gov.uk/ukpga/2022/9/section/6",
        "https://www.legislation.gov.uk/ukpga/2022/9/section/7",
    ]

    def formula(person, period, parameters):
        # An election for another year must not carry over.
        return person.filled_array(False)
