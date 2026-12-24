from policyengine_uk.model_api import *


class school_travel_nearer_suitable_school_count(Variable):
    value_type = float
    entity = Person
    label = "School travel nearer suitable school count"
    definition_period = YEAR
    quantity_type = STOCK
    default_value = -1
    unit = "school"
    reference = "https://www.legislation.gov.uk/ukpga/1996/56/schedule/35B"
    documentation = "Count of nearer suitable qualifying schools with available places; float storage solely to validate exact integral facts; -1 missing,0 knownzero, noninteger, negative or nonfinite invalid."

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable=baseline_variable)
        # Keep a fraction that shows the count is not whole.
        self.dtype = np.float64

    def formula(person, period, parameters):
        return person.filled_array(-1)
