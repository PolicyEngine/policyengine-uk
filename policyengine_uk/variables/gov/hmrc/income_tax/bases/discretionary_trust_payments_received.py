from policyengine_uk.model_api import *


class discretionary_trust_payments_received(Variable):
    value_type = float
    entity = Person
    label = "Payments received from discretionary trusts, never below nil"
    documentation = (
        "The amount paid by discretionary and accumulation trusts "
        "(discretionary_trust_payments), with a negative entry counted as nil "
        "for each person. Income tax grosses up this amount, and the means "
        "tests that count the payment read it."
    )
    definition_period = YEAR
    unit = GBP
    reference = dict(
        title="Income Tax Act 2007 s. 493",
        href="https://www.legislation.gov.uk/ukpga/2007/3/section/493",
    )

    def formula(person, period, parameters):
        return max_(0, person("discretionary_trust_payments", period))
