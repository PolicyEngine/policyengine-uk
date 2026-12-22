from policyengine_uk.model_api import *


class firm_public_lending_right_received(Variable):
    value_type = float
    entity = Firm
    label = "Public Lending Right received (memo)"
    documentation = (
        "The Public Lending Right the firm received in the year on "
        "interests it holds (the right can be assigned or inherited, though "
        "most holders are individual authors): firm_plr_loans_below_maximum "
        "times the rate per loan plus firm_plr_authors_at_maximum times the "
        "£6,600 maximum. The rate is dated from each order's commencement, "
        "so a model year shows the February payment before it starts "
        "(2025-26 reads 11.76p, 2026-27 reads 12.40p, carried to 2027-28, "
        "not a forecast). Years with no coded rate, before 2024-25, give 0. "
        "A royalty set by law for library loans: not support and not a "
        "service sold, so a memo in no total."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/uksi/1982/719/schedule/APPENDIX/paragraph/46",
        "https://www.legislation.gov.uk/ukpga/1979/10/section/1",
    ]

    def formula(firm, period, parameters):
        p = parameters(period).gov.dcms.public_lending_right
        loans = max_(firm("firm_plr_loans_below_maximum", period), 0)
        authors = max_(firm("firm_plr_authors_at_maximum", period), 0)
        amount = loans * p.rate_per_loan + authors * p.maximum_payment
        return where(p.rate_per_loan > 0, amount, 0)
