from policyengine_uk.model_api import *
from policyengine_uk.utils.overlapping_benefits import carer_support_payable_weeks


class carer_additional_person_payment(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = GBP
    label = "Carer Additional Person Payment"
    documentation = (
        "From 15 March 2026, each additional qualifying person brings a "
        "tax-exempt payment for each week Carer Support Payment remains "
        "payable after overlap. Supply carer_additional_person_weeks for "
        "known qualifying weeks, or carer_support_payment_weeks for the "
        "underlying payable weeks. A payment in whole weeks with more overlap "
        "than was deducted can show that some weeks were cancelled. "
        "Otherwise we use a part-year pre-overlap award "
        "or divide paid CSP by its reduced weekly rate for steady overlap "
        "and by the unreduced rate otherwise. A part-year award gives its own "
        "weeks only where the overlap can be steady: State Pension when paid "
        "CSP is what a steady pension leaves, or other benefits that take at "
        "most half of the award. Otherwise we divide paid CSP by the "
        "unreduced rate. A war widow's pension counts as steady for the weeks "
        "in war_widows_pension_weeks: the award weeks in which it leaves "
        "nothing don't count. "
        "Entered Maternity Allowance weeks take precedence over annual "
        "estimates where the amounts identify the payable weeks, including "
        "separate main-rate ESA weeks confirmed by paid CSP. "
        "Annual amounts cover 52 weeks. "
        "The annual snapshot first includes the payment in "
        "2026-27 and misses the March 2026 start."
    )
    reference = [
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/14B",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/16",
        "https://www.legislation.gov.uk/uksi/2026/93/made",
        "https://www.legislation.gov.uk/uksi/2026/246/made",
    ]

    def formula(person, period, parameters):
        scotland = parameters(period).gov.social_security_scotland
        count = max_(person("carer_additional_people_count", period), 0)
        weeks = carer_support_payable_weeks(
            person,
            period,
            scotland.carer_support_payment,
            additional=True,
            parameters=parameters,
        )
        return count * weeks * scotland.carer_additional_person_payment.rate
