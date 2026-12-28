from policyengine_uk.model_api import *


class firm_recoverable_benefits_paid(Variable):
    value_type = float
    entity = Firm
    label = "Recoverable benefits the firm repaid and could not set off"
    documentation = (
        "An amount supplied by the firm, not a computed rule: social security "
        "benefits an insurer or other firm that paid compensation for an "
        "injury or disease had to repay to the Department for Work and "
        "Pensions (or the Northern Ireland department), as listed on the "
        "injured person's certificate (Social Security (Recovery of Benefits) "
        "Act 1997 s.6). Enter only the part the firm did not take off the "
        "compensation under s.8: the part it took off is already in the claim "
        "cost it bore. NHS and ambulance charges are separate rows. A term of "
        "firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1997/27/section/6",
        "https://www.legislation.gov.uk/ukpga/1997/27/section/8",
        "https://www.legislation.gov.uk/nisi/1997/1183/article/8",
    )
