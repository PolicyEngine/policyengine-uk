from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class FCAPaymentInstitutionType(Enum):
    NONE = "Not a fee-paying payment service provider or electronic money issuer in G.3, G.4, G.10 or G.11"
    AUTHORISED_PAYMENT_INSTITUTION = "Authorised payment institution, registered account information service provider, or the Post Office when it issues no electronic money (G.3)"
    SMALL_PAYMENT_INSTITUTION = "Small payment institution (G.4)"
    LARGE_ELECTRONIC_MONEY_ISSUER = "Fee-paying electronic money issuer other than a small electronic money institution that is also a fee-paying payment service provider: an authorised electronic money institution with other payment services, or a full credit institution or the Post Office issuing electronic money (G.3 and G.10)"
    SMALL_ELECTRONIC_MONEY_INSTITUTION = "Small electronic money institution that also provides other payment services (G.4 and G.11)"
    LARGE_ELECTRONIC_MONEY_ISSUER_ISSUANCE_ONLY = "Authorised electronic money institution whose only payment services relate to issuing its own electronic money, or a credit union, municipal bank or the National Savings Bank issuing electronic money (G.10)"
    SMALL_ELECTRONIC_MONEY_INSTITUTION_ISSUANCE_ONLY = "Small electronic money institution whose only payment services relate to issuing its own electronic money (G.11)"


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
        "than a small electronic money institution is in G.10, and a small "
        "electronic money institution in G.11. An electronic money issuer is "
        "also in G.3 (or G.4 if it is a small electronic money institution) "
        "only if it is a fee-paying payment service provider: the Glossary "
        "definition of that term leaves out an electronic money issuer whose "
        "only payment service activities relate to issuing its own "
        "electronic money, and a credit union, municipal bank or the "
        "National Savings Bank. Such issuers pay G.10 or G.11 only (the "
        "_ISSUANCE_ONLY types); a credit union, municipal bank or the "
        "National Savings Bank is always in that type. A full credit "
        "institution or the Post Office remains a fee-paying payment service "
        "provider when it issues electronic money, so it is in G.3 and G.10 "
        "(LARGE_ELECTRONIC_MONEY_ISSUER). A full credit institution that "
        "issues none is in G.2, which is not modelled (NONE). A firm in both "
        "a payment services block and "
        "an electronic money block pays both fees (Part 1B). Defaults to "
        "none."
    )
    definition_period = YEAR
    hidden_input = True
    reference = (
        "https://handbook.fca.org.uk/handbook/fees4/fees4s15",
        "https://handbook.fca.org.uk/glossary",
    )
