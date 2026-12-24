from policyengine_uk.model_api import *


class child_maintenance_service_assessed_gross_weekly_income(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    quantity_type = STOCK
    default_value = -1
    unit = GBP
    label = "Child Maintenance Service assessed gross weekly income"
    documentation = (
        "Pounds per week already assessed under the GB 2012-scheme income "
        "rules, before the Schedule 1 paragraph 2(3) relevant-other-child "
        "reduction. This is a weekly snapshot in the supplied assessment year, "
        "not annual earnings or an annual payment. The default -1 means "
        "unreported; an explicit zero is known zero, outside this basic "
        "component's supported domain. No income is inferred from salary, and "
        "the input is not carried to another year."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2012/2677/regulation/34",
        "https://www.legislation.gov.uk/ukpga/1991/48/schedule/1/paragraph/2",
    )

    def formula(person, period, parameters):
        return -1
