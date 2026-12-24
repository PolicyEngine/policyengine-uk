from policyengine_uk.model_api import *


class school_travel_walking_distance(Variable):
    value_type = float
    entity = Person
    label = "School travel walking distance"
    definition_period = YEAR
    quantity_type = STOCK
    default_value = -1
    unit = "mile"
    reference = "https://www.legislation.gov.uk/ukpga/1996/56/schedule/35B"
    documentation = "Assessed walking-route distance in miles. For ordinary and extended lower-distance tests, use the shortest reasonably safe accompanied route. For an unsafe-route assessment, record the assessed route length even when unsafe; distance alone does not certify safety. Report safety and absence of a safe alternative separately. Use -1 when the relevant distance has not been assessed."

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable=baseline_variable)
        # Keep a distance just over a limit above it.
        self.dtype = np.float64

    def formula(person, period, parameters):
        return person.filled_array(-1)
