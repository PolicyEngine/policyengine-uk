from policyengine_uk.model_api import *


class firm_statutory_holiday_pay_share(Variable):
    value_type = float
    entity = Firm
    label = "Share of the year that is statutory paid holiday (memo)"
    documentation = (
        "Statutory weeks of paid annual leave divided by 52: 5.6 weeks, 4 "
        "under reg 13(1) plus 1.6 under reg 13A of the Working Time "
        "Regulations 1998 (gov.dbt.employment_rights.holiday.statutory_weeks). "
        "Holiday pay is a week's pay for each week of leave (reg 16), so this "
        "is the share of a full-year worker's pay that is pay for statutory "
        "holiday. A memo, with no pound value: holiday pay is part of every "
        "worker's normal pay and already in firm_paybill. Not modelled: "
        "contractual leave above the minimum, and accrual at 12.07% of hours "
        "for irregular-hours and part-year workers (reg 15B). Northern "
        "Ireland's Working Time Regulations were not checked, so firms there "
        "give 0."
    )
    definition_period = YEAR
    unit = "/1"
    reference = (
        "https://www.legislation.gov.uk/uksi/1998/1833/regulation/13",
        "https://www.legislation.gov.uk/uksi/1998/1833/regulation/13A",
        "https://www.legislation.gov.uk/uksi/1998/1833/regulation/16",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.dbt.employment_rights.holiday
        region = firm("firm_region", period)
        in_ni = region == region.possible_values.NORTHERN_IRELAND
        return where(in_ni, 0, p.statutory_weeks / WEEKS_IN_YEAR)
