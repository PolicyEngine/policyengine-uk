from policyengine_uk.model_api import *


class child_maintenance_service_qualifying_children(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    quantity_type = STOCK
    default_value = -1
    label = "Child Maintenance Service assessed qualifying children"
    documentation = (
        "Explicit statutory qualifying-child count for this paying parent under "
        "the GB 2012-scheme assessment, not the number of children resident in "
        "the model household. The default -1 means unreported; zero is an "
        "explicitly assessed count outside the basic component's supported "
        "domain. A count that is not a whole number gives no rate. The model "
        "checks the 32-bit number it stores, and a value close enough to a "
        "whole number is stored as that number: 1.99999999 as 2. The input "
        "applies only in the supplied year."
    )
    reference = ("https://www.legislation.gov.uk/ukpga/1991/48/schedule/1/paragraph/2",)

    def formula(person, period, parameters):
        return -1
