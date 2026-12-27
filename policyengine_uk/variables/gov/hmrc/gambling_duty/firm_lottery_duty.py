from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.excise import fiscal_year_segments


class firm_lottery_duty(Variable):
    value_type = float
    entity = Firm
    label = "Lottery duty on the firm"
    documentation = (
        "Lottery duty, which the promoter of the lottery pays (Finance Act "
        "1993 s.27): the price of the chargeable tickets, floored at 0, times "
        "the gov.hmrc.gambling_duty.lottery.rate that household lottery_duty "
        "reads. Not modelled: years before 2024-25 (0)."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1993/34/section/24",
        "https://www.legislation.gov.uk/ukpga/1993/34/section/25",
        "https://www.legislation.gov.uk/ukpga/1993/34/section/27",
    )

    def formula_2024(firm, period, parameters):
        ticket_sales = max_(firm("firm_lottery_ticket_sales", period), 0)
        total = 0
        for rates, share in fiscal_year_segments(
            parameters.gov.hmrc.gambling_duty.lottery, period.start.year
        ):
            total += ticket_sales * rates.rate * share
        return total
