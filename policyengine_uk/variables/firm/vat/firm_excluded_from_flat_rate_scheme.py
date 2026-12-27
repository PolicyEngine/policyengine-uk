from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_excluded_from_flat_rate_scheme(Variable):
    label = "Excluded from the VAT flat rate scheme"
    documentation = (
        "Whether the firm cannot use the flat rate scheme whatever its "
        "turnover: a tour operator; a business with a capital goods scheme "
        "item, or intending to acquire one; a business using a margin "
        "scheme; one eligible for group registration, registered as a "
        "division or associated with another person, now or in the past 24 "
        "months, unless HMRC accepts there is no risk to the revenue; or, "
        "for a firm joining, one with a VAT offence, compounded settlement "
        "or dishonesty penalty, or that left the scheme, in the past year "
        "(regs 55L(1)(b) to (d) and (3), 55M(1)(c) to (f)). Those last two "
        "stop a firm joining but do not make a continuing member leave, so "
        "leave the flag false for a continuing member excluded only by "
        "them. Defaults to false. firm_n_associated_companies is not used: "
        "corporation tax association is not the reg 55A(2) test."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = bool
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/uksi/1995/2518/regulation/55L",
        "https://www.legislation.gov.uk/uksi/1995/2518/regulation/55M",
    )
