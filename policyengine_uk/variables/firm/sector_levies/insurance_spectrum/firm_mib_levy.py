from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_mib_levy(Variable):
    value_type = float
    entity = Firm
    label = "Motor Insurers' Bureau levy"
    documentation = (
        "Levy the Motor Insurers' Bureau charges its members to fund "
        "compensation for victims of uninsured and untraced drivers. A "
        "motor policy must be issued by an authorised insurer, which means a "
        "member of the MIB (Road Traffic Act 1988 ss145(2) and 95(2)), so "
        "every motor insurer pays. The MIB sets the levy under its articles "
        "of association by agreement with its members and allocates it by "
        "motor premium income; neither a rate nor a total is published on "
        "an HTML page, so amount supplied by the firm; not a computed rule "
        "(firm_mib_levy_amount). Not modelled: the allocation by premium "
        "class and Northern Ireland's separate arrangements."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1988/52/section/145",
        "https://www.legislation.gov.uk/ukpga/1988/52/section/95",
        "https://www.mib.org.uk/about-mib/",
    )

    def formula(firm, period, parameters):
        return max_(firm("firm_mib_levy_amount", period), 0)
