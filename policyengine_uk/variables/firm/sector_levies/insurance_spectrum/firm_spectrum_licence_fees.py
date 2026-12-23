from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

KHZ_PER_MHZ = 1_000
BANDS = ("mhz_900", "mhz_1800", "mhz_2100")


class firm_spectrum_licence_fees(Variable):
    value_type = float
    entity = Firm
    label = "Mobile spectrum annual licence fees"
    documentation = (
        "Annual licence fees Ofcom charges holders of national mobile "
        "spectrum licences under the Wireless Telegraphy Act 2006 ss12 and "
        "13. For each band the fee is S = rate x N x CPIt / CPI0, rounded "
        "down to a whole pound: N is the kilohertz held, the rate is £1,032 "
        "per kHz for 900 MHz and £760 for 1800 MHz from 31 October 2025 (SI "
        "2025/967 regs 3 and 4) and £722 for 2100 MHz from 31 October 2026 "
        "(SI 2025/1053 reg 3), CPI0 is the CPI for September 2024 and CPIt "
        "the latest CPI available on 30 September before payment. Each fee "
        "is due on 31 October; model year Y holds the payment of 31 October "
        "Y. Paid by mobile network operators; 0 when no spectrum is held. "
        "Not modelled: the one-off 2100 MHz charge of £622 per kHz due 4 "
        "January 2026 (SI 2025/1053 reg 5), one-off sums for 3.4 and 3.6 GHz "
        "(SI 2022/1091), payments before 31 October 2025, instalments, and "
        "every other licence class in SI 2020/1068 Sch 2 (business radio, "
        "fixed links, satellite and others), which are many small fees."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2025/967/made",
        "https://www.legislation.gov.uk/uksi/2025/1053/made",
        "https://www.legislation.gov.uk/ukpga/2006/36/section/12",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.ofcom.spectrum.annual_licence_fee
        if not p.in_force:
            return firm.empty_array()
        uprating = p.cpi_latest / p.cpi_base
        total = np.zeros(firm.count, dtype=np.float64)
        for band in BANDS:
            mhz = max_(firm(f"firm_mobile_spectrum_{band}", period), 0)
            # N is a whole number of kilohertz; rounding it removes the
            # float32 error in the MHz input (34.8 is stored as 34.7999...).
            khz = np.round(mhz.astype(np.float64) * KHZ_PER_MHZ)
            # Each regulation rounds the sum down to a whole pound. The
            # result is stored as float32, so sums above about £16m are held
            # to the nearest few pounds.
            total += np.floor(p.rate[band] * khz * uprating + 1e-6)
        return total
