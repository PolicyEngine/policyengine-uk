from policyengine_uk.model_api import *


class discretionary_trust_income(Variable):
    value_type = float
    entity = Person
    label = "Income from discretionary trusts, with the tax treated as paid"
    documentation = (
        "Payments from discretionary and accumulation trusts, grossed up at the "
        "trust rate. Income tax charges this amount as non-savings income: "
        "savings income is interest and the other income that Income Tax Act "
        "2007 s. 18(3) and (4) list, and a discretionary payment is none of "
        "them, whatever the trust's own income was."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Income Tax Act 2007 s. 494(2)",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/494",
        ),
        dict(
            title="Income Tax Act 2007 s. 18",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/18",
        ),
        dict(
            title="Income Tax (Trading and Other Income) Act 2005 s. 683",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/683",
        ),
    ]

    def formula(person, period, parameters):
        return add(
            person,
            period,
            ["discretionary_trust_payments_received", "discretionary_trust_tax_credit"],
        )
