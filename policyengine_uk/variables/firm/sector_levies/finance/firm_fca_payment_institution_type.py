from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class FCAPaymentInstitutionType(Enum):
    NONE = "Not a fee-paying payment service provider or electronic money issuer in G.3, G.4, G.10 or G.11"
    AUTHORISED_PAYMENT_INSTITUTION = "Authorised payment institution, registered account information service provider or the Post Office (G.3)"
    SMALL_PAYMENT_INSTITUTION = "Small payment institution (G.4)"
    LARGE_ELECTRONIC_MONEY_ISSUER = "Fee-paying electronic money issuer other than a small electronic money institution (G.3 and G.10)"
    SMALL_ELECTRONIC_MONEY_INSTITUTION = (
        "Small electronic money institution (G.4 and G.11)"
    )


class firm_fca_payment_institution_type(Variable):
    value_type = Enum
    possible_values = FCAPaymentInstitutionType
    default_value = FCAPaymentInstitutionType.NONE
    entity = Firm
    label = "FCA payment services and electronic money fee type"
    documentation = (
        "Which FCA periodic fee blocks in FEES 4 Annex 11R the firm falls "
        "into, by its authorisation or registration (Parts 2 and 2A). An "
        "authorised payment institution, registered account information "
        "service provider or the Post Office is in G.3. A small payment "
        "institution is in G.4. A fee-paying electronic money issuer other "
        "than a small electronic money institution is in G.3 for its "
        "payment services and G.10 for its electronic money; a small "
        "electronic money institution is in G.4 and G.11. A firm that is "
        "both pays both fees (Part 1B). Defaults to none."
    )
    definition_period = YEAR
    hidden_input = True
    reference = ("https://handbook.fca.org.uk/handbook/fees4/fees4s15",)
