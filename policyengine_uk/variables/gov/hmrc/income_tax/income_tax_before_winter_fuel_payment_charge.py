from policyengine_uk.model_api import *


class income_tax_before_winter_fuel_payment_charge(Variable):
    value_type = float
    entity = Person
    label = "Income Tax before the winter fuel payment charge"
    documentation = (
        "Step 5 tax less the capped Step 6 reductions, plus Step 7 charges other than "
        "the winter fuel payment charge. Several benefit means tests use this amount "
        "because entitlement to a relevant benefit can itself affect the charge."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Income Tax Act 2007 s. 23",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/23",
        ),
        dict(
            title="Income Tax (Earnings and Pensions) Act 2003 s. 681I",
            href="https://www.legislation.gov.uk/ukpga/2003/1/section/681I",
        ),
    ]

    def formula(person, period, parameters):
        # ITA 2007 s. 29(2) limits reductions to the Step 5 tax. Add the
        # non-WFP Step 7 charges only after that deduction, so excess
        # reductions cannot offset them.
        tax_left_after_step_6 = max_(
            0,
            person("income_tax_pre_charges", period)
            - person("income_tax_reductions", period),
        )
        return tax_left_after_step_6 + person("income_tax_charges", period)
