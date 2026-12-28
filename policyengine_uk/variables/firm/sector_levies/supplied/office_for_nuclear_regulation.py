from policyengine_uk.model_api import *


class firm_onr_charges_paid(Variable):
    value_type = float
    entity = Firm
    label = "Office for Nuclear Regulation charges"
    documentation = (
        "An amount supplied by the firm, not a computed rule: what the firm "
        "paid the Office for Nuclear Regulation for its work on nuclear "
        "safety, civil nuclear security, safeguards and the transport of "
        "radioactive material. ONR bills the cost of the time it records and "
        "passes on its outside costs, so no rate is published (Health and "
        "Safety and Nuclear (Fees) Regulations 2022 reg 16 for safety; ONR's "
        "page names the law for the other three). Great Britain. A term of "
        "firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://onr.org.uk/our-work/how-we-regulate/our-regulatory-charges",
        "https://www.legislation.gov.uk/uksi/2022/1378/regulation/16",
    )
