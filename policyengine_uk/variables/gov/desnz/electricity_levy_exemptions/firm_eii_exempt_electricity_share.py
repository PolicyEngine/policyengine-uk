from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.energy_levies import (
    certificate_hundredths,
    in_northern_ireland,
)


class firm_eii_exempt_electricity_share(Variable):
    value_type = float
    entity = Firm
    label = "Share of the firm's electricity exempt as EII excluded electricity"
    documentation = (
        "firm_eii_excluded_electricity_share, clipped to 0 to 1, times "
        "gov.desnz.electricity_levy_exemptions.eii.exempt_proportion: 85% of "
        "the certified electricity to 31 March 2024 and 100% from 1 April 2024 "
        "(the British Industry Supercharger). The result is rounded to the "
        "nearest hundredth, with 0.005 rounded upwards, as the certificate must "
        "state it (SI 2015/721 reg. 11(1)(a)). The product is worked out exactly on "
        "the share as written, to at least six significant figures. The rounding still applies from 1 "
        "April 2024: SI 2024/419 reg. 6 removed only the 0.85 factor, in reg. "
        "11(2). In law each certified meter has its own rounded proportion; the "
        "model treats a firm with several as having one. Each Great Britain levy takes it "
        "off its base where gov.desnz.electricity_levy_exemptions.eii.in_effect "
        "is true for that levy. It is 0 in Northern Ireland, which has no such "
        "exemption. The exemption lowers the levy the firm bears; it is not "
        "support received."
    )
    definition_period = YEAR
    unit = "/1"
    reference = (
        "https://www.legislation.gov.uk/uksi/2015/721/regulation/11",
        "https://www.legislation.gov.uk/uksi/2024/419/regulation/6/made",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.desnz.electricity_levy_exemptions.eii
        share = clip(firm("firm_eii_excluded_electricity_share", period), 0, 1)
        hundredths = certificate_hundredths(share, p.exempt_proportion)
        certificate = hundredths.astype(np.float64) / 100
        return where(in_northern_ireland(firm, period), 0, certificate)
