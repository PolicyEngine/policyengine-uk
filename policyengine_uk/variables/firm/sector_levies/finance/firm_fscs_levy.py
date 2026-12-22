from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_fscs_levy(Variable):
    value_type = float
    entity = Firm
    label = "FSCS levy"
    documentation = (
        "Levy the Financial Services Compensation Scheme raises on "
        "authorised firms for compensation costs and management expenses "
        "(FCA Handbook FEES 6 and the PRA Rulebook). The FSCS sets a levy "
        "for each funding class and shares it among the class's firms by "
        "their tariff base. The class totals for 2026/27 are published only "
        "in the FSCS Outlook PDF and the class tariff bases are not "
        "published, so the levy is not computed: amount supplied by the "
        "firm; not a computed rule (firm_fscs_levy_amount). The total levy "
        "for 2026/27 (£247 million) is a memo parameter, gov.fscs.levy.total. "
        "Not modelled: the class allocation, class levy limits, the retail "
        "pool and any supplementary or recapitalisation levy."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.fscs.org.uk/about-us/funding/levy-info/",
        "https://protected.fscs.org.uk/media/press/2026/may/fscs-spring-forecast-sets-levy-at-247m-for-202627/",
    )

    def formula(firm, period, parameters):
        return max_(firm("firm_fscs_levy_amount", period), 0)
