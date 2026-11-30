from policyengine_uk.model_api import *


class married_couples_allowance_deduction(Variable):
    value_type = float
    entity = Person
    label = "Married Couple's Allowance tax reduction before the Step 5 cap"
    reference = [
        dict(
            title="Income Tax Act 2007 s. 45",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/45",
        ),
        dict(
            title="Income Tax Act 2007 s. 46",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/46",
        ),
        dict(
            title="Income Tax Act 2007 s. 29(2) and (3)",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/29",
        ),
    ]
    documentation = (
        "Multiplies the supplied allowance amount by the reduction rate. The "
        "capped_mcad formula applies the limit on tax available at Step 5."
    )
    definition_period = YEAR
    unit = GBP

    def formula(person, period, parameters):
        rate = parameters(
            period
        ).gov.hmrc.income_tax.allowances.married_couples_allowance.deduction_rate
        return person("married_couples_allowance", period) * rate
