from policyengine_uk.model_api import *


class child_maintenance_service_shared_care_nights(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    quantity_type = STOCK
    default_value = -1
    label = "Child Maintenance Service assessed nights of shared care a year"
    documentation = (
        "Nights a year that each qualifying child stays with this paying "
        "parent, as assessed under regulations 46 and 47. Every qualifying "
        "child must stay the same number of nights, or a number in the same "
        "band; leave this unreported if they do not. The default -1 means "
        "unreported; an explicit zero means no shared care. The input applies "
        "only in the supplied year."
    )
    reference = (
        "https://www.legislation.gov.uk/ukpga/1991/48/schedule/1/paragraph/7",
        "https://www.legislation.gov.uk/ukpga/1991/48/schedule/1/paragraph/8",
        "https://www.legislation.gov.uk/uksi/2012/2677/regulation/46",
    )

    def formula(person, period, parameters):
        return -1
