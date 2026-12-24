from policyengine_uk.model_api import *
from policyengine_uk.utils.carried_inputs import latest_entered_amount


class blind_persons_allowance(Variable):
    value_type = float
    entity = Person
    label = "Blind Person's Allowance for the year"
    documentation = (
        "The allowance for a person who is blind (is_blind) and claims it "
        "(claims_blind_persons_allowance). An amount can be entered instead, "
        "for example where a spouse has transferred an unused part of the "
        "allowance, which the model does not work out."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/ukpga/2007/3/section/38"
    unit = GBP

    def formula(person, period, parameters):
        claims = person("claims_blind_persons_allowance", period)
        if not claims.any():
            # Core then carries an earlier year's entered amount forward, or
            # uses nil.
            return None
        amount = parameters(
            period
        ).gov.hmrc.income_tax.allowances.blind_persons_allowance.amount
        return where(
            claims,
            where(person("is_blind", period), amount, 0),
            latest_entered_amount(person, "blind_persons_allowance", period),
        )
