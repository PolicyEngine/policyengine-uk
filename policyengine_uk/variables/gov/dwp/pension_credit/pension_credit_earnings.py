from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_amount


class pension_credit_earnings(Variable):
    label = "earnings for Pension Credit"
    documentation = (
        "Earnings of the claimant and partner. A claimant's income includes "
        "their partner's (State Pension Credit Act 2002 s.5), but not that of "
        "children or young persons in the family. Earnings include statutory "
        "sick, maternity and paternity pay (State Pension Credit Regulations "
        "2002 reg. 17A(2)(h) and (i)), listed in "
        "gov.dwp.pension_credit.guarantee_credit.statutory_payments."
    )
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2002/16/section/5",
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/17A",
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/17B",
        "https://www.legislation.gov.uk/uksi/1996/2745/regulation/13",
    )

    def formula(benunit, period, parameters):
        gc = parameters(period).gov.dwp.pension_credit.guarantee_credit
        sources = list(gc.earnings_sources) + list(gc.statutory_payments)
        person = benunit.members
        # A loss in one employment is not set against earnings in another
        # (Computation of Earnings Regs 1996 reg. 13(12), applied by SPC
        # Regs 2002 reg. 17B(5)(b)), so a negative source counts as nil.
        # Add the pennies that the stored amounts stand for, so that whole
        # pennies stay whole.
        earnings = sum(
            max_(0, exact_amount(person(source, period))) for source in sources
        )
        return benunit.sum(earnings * person("is_claimant_or_partner", period))
