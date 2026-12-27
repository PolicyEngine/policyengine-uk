from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

BANDS = ("domestic", "band_a", "band_b", "band_c")


class air_passenger_duty_child_exemption(Variable):
    value_type = float
    entity = Firm
    label = "Air passenger duty child exemption (memo)"
    documentation = (
        "Memo line: the air passenger duty the firm would pay on the children "
        "exempt under Finance Act 1994 s.31(4ZA) (under 16, in standard class "
        "on every flight) if they were chargeable: each "
        "firm_apd_exempt_child_passengers_<band> input times its band's "
        "reduced rate (s.30), the rate for standard class travel. The "
        "chargeable passenger inputs already leave these children out, so "
        "this is not subtracted from air_passenger_duty, is in no total, and "
        "is not support. Rates are read at 30 April, so the rates from 1 April "
        "apply to the whole year; before 2015-16 the rates, and so the memo, "
        "are 0. Until 2022-23 domestic journeys read the band A rate and band "
        "C journeys the band B rate, as in air_passenger_duty. Negative inputs "
        "count as 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1994/9/section/30",
        "https://www.legislation.gov.uk/ukpga/1994/9/section/31",
        "https://www.legislation.gov.uk/ukpga/2015/11/section/57",
    )

    def formula(firm, period, parameters):
        rate = parameters(period).gov.hmrc.air_passenger_duty.rate
        relief = 0
        for band in BANDS:
            children = firm(f"firm_apd_exempt_child_passengers_{band}", period)
            relief = relief + max_(children, 0) * rate[band].reduced
        return relief
