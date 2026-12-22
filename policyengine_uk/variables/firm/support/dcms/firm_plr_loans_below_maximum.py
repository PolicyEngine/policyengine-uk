from policyengine_uk.model_api import *


class firm_plr_loans_below_maximum(Variable):
    value_type = float
    entity = Firm
    label = "Public Lending Right loans below the maximum"
    documentation = (
        "Estimated library loans, in the scheme year behind the payment "
        "received in the year, of books in which the firm holds a "
        "registered Public Lending Right interest, for authors whose "
        "payment is below the maximum. Enter 0 if the firm's total payment "
        "is under £1, when nothing is paid. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/uksi/1982/719/schedule/APPENDIX/paragraph/46"
    )
