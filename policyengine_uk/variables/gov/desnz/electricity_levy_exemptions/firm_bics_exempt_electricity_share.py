from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.energy_levies import (
    bics_tier,
    certificate_hundredths,
    in_northern_ireland,
)


class firm_bics_exempt_electricity_share(Variable):
    value_type = float
    entity = Firm
    label = "Share of the firm's electricity exempt as BICS excluded electricity"
    documentation = (
        "The British Industrial Competitiveness Scheme tier (SI 2026/1171 reg. "
        "8), times 1 less the share of the firm's electricity on an EII "
        "certificate, rounded to the nearest hundredth as the certificate states "
        "it (reg. 8(5)), so no electricity is exempt twice. The tier "
        "tests firm_bics_relevant_electricity_share as a share of the "
        "electricity not on an EII certificate (steps 4 to 6 of the scheme's "
        "guidance for applicants, section 4.8): 0 at the "
        "lower threshold (25%) or below, the partial exemption (50%) above it "
        "and below the upper threshold (50%), and the full exemption (100%) at "
        "or above it. The test is exact: the relevant share against the threshold "
        "times the electricity not on an EII certificate, on the share as "
        "written, to at least six significant figures. If all the electricity is on an EII certificate it is 0. In "
        "law the tier is set per manufacturing site (reg. 8(2)); the model "
        "treats the firm as one site. Each levy takes it off its base where "
        "gov.desnz.electricity_levy_exemptions.bics.in_effect is true for that "
        "levy, from 2027-28. It is 0 in Northern Ireland: the scheme applies "
        "in Great Britain only. The exemption lowers the levy the firm bears; "
        "it is not support received."
    )
    definition_period = YEAR
    unit = "/1"
    reference = (
        "https://www.legislation.gov.uk/uksi/2026/1171/regulation/8/made",
        "https://www.gov.uk/government/publications/british-industrial-competitiveness-scheme-business-guidance/british-industrial-competitiveness-scheme-guidance-for-applicants",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.desnz.electricity_levy_exemptions.bics
        relevant = clip(firm("firm_bics_relevant_electricity_share", period), 0, 1)
        certified = clip(firm("firm_eii_excluded_electricity_share", period), 0, 1)
        remainder = 100 - certificate_hundredths(certified)
        tier = bics_tier(relevant, remainder, p)
        exempt = tier * remainder.astype(np.float64) / 100
        return where(in_northern_ireland(firm, period), 0, exempt)
