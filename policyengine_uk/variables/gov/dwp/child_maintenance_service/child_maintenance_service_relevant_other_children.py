from policyengine_uk.model_api import *


class child_maintenance_service_relevant_other_children(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    quantity_type = STOCK
    default_value = -1
    label = "Child Maintenance Service assessed relevant other children"
    documentation = (
        "Explicit statutory relevant-other-child count accepted for this paying "
        "parent's GB 2012-scheme assessment. It is not inferred from household "
        "membership or Child Benefit. The default -1 means unreported; an "
        "explicit zero means known none and permits calculation. A count that "
        "is not a whole number gives no rate that depends on income. The model "
        "checks the number as stored, to about seven significant digits, "
        "so 1.99999999 counts as 2. The input applies only in the supplied assessment year."
    )
    reference = ("https://www.legislation.gov.uk/ukpga/1991/48/schedule/1/paragraph/2",)

    def formula(person, period, parameters):
        return -1
