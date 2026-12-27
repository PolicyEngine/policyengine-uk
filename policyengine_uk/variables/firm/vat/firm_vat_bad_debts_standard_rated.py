from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_vat_bad_debts_standard_rated(Variable):
    label = "Bad debts on standard-rated supplies qualifying for VAT bad debt relief"
    documentation = (
        "The consideration, including VAT, for the firm's standard-rated "
        "supplies that it wrote off in its accounts as a bad debt in the "
        "year and that qualifies for bad debt relief: VAT on the supply was "
        "accounted for and paid, at least 6 months have passed since the "
        "later of the date of supply and the date payment was due, and the "
        "claim is in time (VATA 1994 s.36; VAT Notice 700/18 sections 2.2 "
        "and 2.3). Leave out any part later received. Relief is the VAT "
        "fraction of this amount (firm_vat_bad_debt_relief), at this year's "
        "rate. Leave it at 0 for a firm on the cash accounting scheme, which "
        "never pays VAT on unpaid sales. Defaults to 0; negative values are "
        "read as 0."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1994/23/section/36",
        "https://www.gov.uk/guidance/relief-from-vat-on-bad-debts-notice-70018",
    )
