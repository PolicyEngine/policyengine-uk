from policyengine_uk.model_api import *


class housing_benefit_board_and_attendance_determination(Variable):
    value_type = bool
    entity = BenUnit
    label = (
        "Determination that a substantial part of the rent is for board and attendance"
    )
    documentation = (
        "Whether the rent officer in Great Britain or the Housing Executive "
        "in Northern Ireland has determined that a substantial part of the "
        "family's rent is fairly attributable to board and attendance. Housing "
        "Benefit then uses the maximum rent outside the Local Housing Allowance. "
        "A charge for meals alone does not establish this determination."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/13C",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/13C",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/14C",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/14C",
    )
