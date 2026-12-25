from policyengine_uk.model_api import *


class ChildMaintenanceServiceRoute(Enum):
    UNREPORTED = "Unreported"
    INCOME = "Rate set by gross weekly income"
    FLAT_RATE_BENEFIT = "Flat rate because of a prescribed benefit"
    FLAT_RATE_BENEFIT_PARTNER_ALSO_PAYS = (
        "Flat rate because of a prescribed benefit, with a partner who also pays"
    )
    NIL_RATE = "Nil rate"


class child_maintenance_service_assessed_route(Variable):
    value_type = Enum
    possible_values = ChildMaintenanceServiceRoute
    default_value = ChildMaintenanceServiceRoute.UNREPORTED
    entity = Person
    definition_period = YEAR
    quantity_type = STOCK
    label = "Child Maintenance Service assessed route to a rate"
    documentation = (
        "What decides this paying parent's rate in an assessed GB 2012-scheme "
        "case. Each of the four values below confirms that there is such a "
        "case, with no variation and no other maintenance arrangement under "
        "paragraph 5A. A stored code that is none of the five values gives no "
        "rate. INCOME: none of the values below applies, so gross "
        "weekly income sets the nil, flat, reduced or basic rate. "
        "FLAT_RATE_BENEFIT: neither NIL_RATE nor "
        "FLAT_RATE_BENEFIT_PARTNER_ALSO_PAYS applies, and the paying parent "
        "receives a benefit, pension or allowance in regulation 44(1), or "
        "they or their partner receive one in regulation 44(2). Universal "
        "Credit counts only if it is worked out on the basis that the paying "
        "parent has no earned income. "
        "FLAT_RATE_BENEFIT_PARTNER_ALSO_PAYS: the partner is also a "
        "non-resident parent with a maintenance calculation in force, and "
        "either of them receives a benefit in regulation 44(2). NIL_RATE: the "
        "paying parent is of a description in regulation 45(1), or their "
        "income is below the nil-rate limit even with the benefits that "
        "regulation 45(2) adds. Where more than one of these describes the "
        "case, NIL_RATE comes first, then "
        "FLAT_RATE_BENEFIT_PARTNER_ALSO_PAYS, then FLAT_RATE_BENEFIT. The "
        "input applies only in the supplied year."
    )
    reference = (
        "https://www.legislation.gov.uk/ukpga/1991/48/schedule/1/paragraph/4",
        "https://www.legislation.gov.uk/ukpga/1991/48/schedule/1/paragraph/5",
        "https://www.legislation.gov.uk/uksi/2012/2677/regulation/44",
        "https://www.legislation.gov.uk/uksi/2012/2677/regulation/45",
    )

    def formula(person, period, parameters):
        return np.full(person.count, "UNREPORTED")
