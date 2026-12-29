from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_higher_rate_share_transfers(Variable):
    value_type = float
    entity = Firm
    label = "Firm share transfers chargeable to stamp taxes at 1.5%"
    documentation = (
        "The consideration, or where there is none the value, of UK securities "
        "transferred in the year to a depositary receipt issuer, or to a clearance "
        "service that has not elected under Finance Act 1986 s.97A, or to their "
        "nominees, chargeable to stamp duty reserve tax or stamp duty at 1.5% (ss.67, "
        "70, 93, 96), for which this firm is the liable person: the issuer of the "
        "depositary receipts or the operator of the clearance service (ss.93(8), "
        "96(6)), or the transferee where that issuer or operator is not resident in "
        "the UK and has no branch or agency there (ss.93(9), 96(7)). Supply the amount "
        "after the exemptions. Since 1 January 2024 (Finance Act 2024 Sch 11) these "
        "include issues of securities, transfers integral to capital raising (s.97AB), "
        "transfers on a first listing with no change of beneficial ownership (s.97AC) "
        "and treasury shares (s.97AD); the charge falls mainly on existing securities "
        "entering the systems. Count each transfer once: stamp duty paid on the "
        "instrument is credited against the reserve tax (ss.93(7), 96(5)). Leave out "
        "transfers within a clearance service and other purchases at 0.5%, which go in "
        "firm_chargeable_share_purchases. Negative values are treated as 0. Defaults "
        "to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1986/41/section/67",
        "https://www.legislation.gov.uk/ukpga/1986/41/section/70",
        "https://www.legislation.gov.uk/ukpga/1986/41/section/93",
        "https://www.legislation.gov.uk/ukpga/1986/41/section/96",
        "https://www.legislation.gov.uk/ukpga/1986/41/section/97A",
        "https://www.legislation.gov.uk/ukpga/1986/41/section/97AB",
        "https://www.legislation.gov.uk/ukpga/1986/41/section/97AC",
        "https://www.legislation.gov.uk/ukpga/2024/3/schedule/11/paragraph/25",
    )
