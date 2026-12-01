from policyengine_uk.model_api import *

# The payments s.681I(6)(a) defines as a "winter fuel payment": the Winter
# Fuel Payment in England and Wales (SI 2025/969) and Northern Ireland (NISR
# 2025/142), and Scotland's Pension Age Winter Heating Payment (SSI 2024/351).
WINTER_FUEL_PAYMENTS = [
    "winter_fuel_payment",
    "pension_age_winter_heating_payment",
]


class winter_fuel_payment_charge(Variable):
    """ITEPA 2003 s.681I(1)(b): "P’s total income for the tax year exceeds
    £35,000". ITA 2007 s.989 supplies the s.23 Step 1 meaning.
    """

    value_type = float
    entity = Person
    label = "winter fuel payment charge"
    documentation = (
        "The charge to income tax that recovers a person's winter fuel "
        "payment: the whole payment, when the person's own total income for "
        "the tax year exceeds the threshold and they are not entitled to a "
        "relevant benefit in the qualifying week. The charge uses annual "
        "benefit receipt as a proxy when qualifying-week entitlement is "
        "unknown. Total income is the income "
        "charged to tax before the Step 2 reliefs (total_income). "
        "It is additional tax at "
        "Step 7 of the income tax calculation, so tax reductions do not "
        "offset it. The payment itself, and who counts as another entitled "
        "person for the shared amounts, are unaffected by the charge."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2003/1/section/681I",
        "https://www.legislation.gov.uk/ukpga/2007/3/section/30",
        "https://www.legislation.gov.uk/ukpga/2026/11/schedule/10",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.hmrc.income_tax.charges.winter_fuel_payment
        payment = add(person, period, WINTER_FUEL_PAYMENTS)
        # s.681I(1)(b) tests total income (ITA 2007 s.23 Step 1), not gross
        # income: it is after employment expenses, capital allowances and the
        # trading and property allowances, and before trade loss relief.
        total_income = person("total_income", period)
        over_threshold = total_income > p.income_threshold
        entitlement = person("winter_fuel_payment_charge_benefit_entitlement", period)
        status = entitlement.possible_values
        on_relevant_benefit = where(
            entitlement == status.UNKNOWN,
            add(person, period, p.relevant_benefits) > 0,
            entitlement == status.ENTITLED,
        )
        return p.in_effect * payment * over_threshold * ~on_relevant_benefit
