from policyengine_uk.model_api import *


class child_maintenance_service_basic_rate_assessment_confirmed(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    quantity_type = STOCK
    default_value = False
    label = "Child Maintenance Service basic-rate assessment confirmed"
    documentation = (
        "Explicit confirmation of a supported GB 2012-scheme basic-rate "
        "assessment for this person in the supplied model year. The caller has "
        "resolved the route, including flat/nil-rate overrides and variations, "
        "and there is no paragraph 5A maintenance-arrangement adjustment. This "
        "does not supply missing assessed income or child counts, establish "
        "eligibility, or confirm a final payable amount. The confirmation is "
        "not carried to another assessment year. "
        "child_maintenance_service_assessed_route covers every rate and "
        "decides if it is also reported."
    )
    reference = (
        "https://www.legislation.gov.uk/ukpga/1991/48/schedule/1/paragraph/1",
        "https://www.legislation.gov.uk/ukpga/1991/48/schedule/1/paragraph/5A",
    )

    def formula(person, period, parameters):
        return False
