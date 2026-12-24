from policyengine_uk.model_api import *


class discretionary_trust_tax_credit(Variable):
    value_type = float
    entity = Person
    label = "Income tax treated as paid on payments from discretionary trusts"
    documentation = (
        "The income tax at the trust rate that a discretionary payment is "
        "treated as having borne, which the person is treated as having paid. "
        "income_tax is the person's whole liability for the year, before this "
        "credit, as it is before PAYE. The household income measures count the "
        "payment with the credit (discretionary_trust_income) and take off "
        "income_tax. So a credit above the tax on the payment, which HMRC sets "
        "against other tax or repays, raises net income."
    )
    definition_period = YEAR
    unit = GBP
    reference = dict(
        title="Income Tax Act 2007 s. 494",
        href="https://www.legislation.gov.uk/ukpga/2007/3/section/494",
    )

    def formula(person, period, parameters):
        rate = parameters(period).gov.hmrc.income_tax.rates.trust
        payments = max_(0, person("discretionary_trust_payments", period))
        return payments * rate / (1 - rate)
