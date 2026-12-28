from policyengine_uk.model_api import *


class firm_hse_pesticides_annual_charge_paid(Variable):
    value_type = float
    entity = Firm
    label = "HSE annual charge on pesticides and older biocides"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the annual "
        "charge the firm paid the Health and Safety Executive as the holder "
        "of an authorisation for a pesticide (plant protection product) or of "
        "a biocide approval under the Control of Pesticides Regulations. It "
        "is a percentage of the firm's UK sales of those products that shares "
        "out the authorities' costs (SI 2011/2132 reg 8). HSE's page gives "
        "percentages for 2017 to 2021 only, so the model does not compute it. "
        "A term of firm_statutory_levies through the fee table. Defaults to "
        "0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.hse.gov.uk/pesticides/applicant-guide/annual-charge.htm",
        "https://www.legislation.gov.uk/uksi/2011/2132/regulation/8",
    )
