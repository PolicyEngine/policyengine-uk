from policyengine_uk.model_api import *


class WinterFuelPaymentChargeBenefitEntitlement(Enum):
    UNKNOWN = "Unknown"
    NOT_ENTITLED = "Not entitled"
    ENTITLED = "Entitled"


class winter_fuel_payment_charge_benefit_entitlement(Variable):
    value_type = Enum
    possible_values = WinterFuelPaymentChargeBenefitEntitlement
    default_value = WinterFuelPaymentChargeBenefitEntitlement.UNKNOWN
    entity = Person
    label = "Qualifying-week benefit entitlement for the Winter Fuel Payment charge"
    documentation = (
        "Whether the person is entitled to any benefit listed in ITEPA 2003 "
        "section 681I(5) on any day in the qualifying week. The week begins "
        "on the third Monday in September of the tax year. When entitlement "
        "is unknown, the charge uses annual benefit receipt as a proxy."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/ukpga/2003/1/section/681I"
